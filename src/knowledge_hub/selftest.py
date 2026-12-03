"""Autoteste local (sem interface gráfica), apenas com dados fictícios.

    KnowledgeHub.exe --autoteste --relatorio C:\\caminho\\autoteste.json
    python -m knowledge_hub --autoteste --relatorio autoteste.json

Executa o ciclo completo numa pasta temporária própria, sem tocar na base de dados nem nas configurações do
utilizador: geração de uma biblioteca fictícia, indexação (com processos de trabalho), pesquisa, filtro de
autoria, classificação, comentários, relações, análise de documento novo, ficha temática e exportação,
cópia de segurança, verificação e reposição. Regista, através dos eventos de auditoria do Python, qualquer
tentativa de comunicação de rede. O relatório JSON não contém texto de documentos.

Serve para validar a instalação num posto de trabalho (incluindo postos com AppLocker, WDAC ou BitLocker):
se o autoteste passar, a aplicação consegue ler, indexar, pesquisar e gravar nesse posto.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

_NET = []
_WATCH = ("socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr",
          "urllib.Request", "http.client.connect", "smtplib.connect", "ftplib.connect", "webbrowser.open")


def _hook(event, args):
    if event in _WATCH:
        try:
            detail = repr(args)[:200]
        except Exception:  # noqa: BLE001
            detail = "?"
        _NET.append({"evento": event, "detalhe": detail})


def _local(detail: str) -> bool:
    return any(x in detail for x in ("'127.0.0.1'", "'localhost'", "'::1'"))


def _is_admin() -> bool | None:
    try:
        if sys.platform == "win32":
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except Exception:  # noqa: BLE001
        return None


def run(report_path: str | None = None, keep: bool = False, workers: int = 2) -> dict:
    from . import __version__, security, tempfiles
    from .config import Config, default_home

    sys.addaudithook(_hook)
    guard_was_installed = security.is_installed()
    old_tmp = (tempfile.tempdir, {k: os.environ.get(k) for k in ("TMP", "TEMP", "TMPDIR")})
    security.install_network_guard()
    blocked_before = len(security.BLOCKED)
    work = Path(tempfile.mkdtemp(prefix="kh_autoteste_"))
    checks: list[dict] = []
    t_start = time.time()

    def check(name, ok, detail="", mandatory=True):
        checks.append({"verificacao": name, "resultado": "aprovado" if ok else ("reprovado" if mandatory else "aviso"),
                       "detalhe": detail, "obrigatoria": mandatory})
        return ok

    def step(name, fn, mandatory=True):
        t = time.time()
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e} | {traceback.format_exc(limit=3)[-400:]}"
        check(name, ok, f"{detail} ({time.time() - t:.1f} s)" if detail else f"{time.time() - t:.1f} s", mandatory)
        return ok

    state: dict = {}
    try:
        from .core.classify import Classifier
        from .core.taxonomy import Taxonomy
        from .demo.generate import generate
        from .demo.ooxml_builders import build_docx
        from .extractors.legacy import find_soffice
        from .extractors import ocr
        from .indexing.library import Library
        from .indexing.service import IndexService
        from .search.engine import SearchEngine, SearchQuery
        from .services import backups
        from .services.related import analyse_new_document
        from .services.relations import RelationFinder
        from .services.theme_sheet import build_theme_sheet, results_to_csv, sheet_to_html
        from .storage import db

        cfg = Config(work / "home")
        cfg.settings.workers = workers
        cfg.settings.backup_before_indexing = True
        tempfiles.use_for_process(cfg.tmp_dir)

        def s_generate():
            state["root"] = generate(work / "dados ficticios ç")
            n = sum(1 for p in state["root"].rglob("*") if p.is_file())
            return n > 10, f"{n} ficheiros fictícios"

        def s_index():
            conn = db.connect(cfg.db_path)
            state["conn"] = conn
            lib = Library(conn)
            for sub in sorted(p for p in state["root"].iterdir() if p.is_dir()):
                lib.add_folder(str(sub))
            rep = IndexService(cfg).run()
            rep2 = IndexService(cfg).run()  # incremental: nada a reler
            state["rep"] = rep
            ok = rep.indexed >= 10 and rep.errors <= 1 and rep2.indexed == 0
            return ok, f"indexados {rep.indexed}, erros {rep.errors} (esperado: 1 ficheiro danificado), " \
                       f"incremental {rep2.indexed}"

        def s_search():
            conn = state["conn"]
            eng = SearchEngine(conn, Taxonomy(cfg.load_taxonomy()), {a["id"]: a for a in cfg.load_authors()})
            state["eng"] = eng
            r = eng.search(SearchQuery(text="cabos submarinos", audit=False))
            r2 = eng.search(SearchQuery(text="drones", audit=False))
            docs = eng.search_documents(SearchQuery(text="direitos de utilização de frequências", audit=False))
            state["r"] = r
            return bool(r and r2), f"{len(r)} + {len(r2)} contributos, {len(docs)} documentos"

        def s_authorship():
            eng = state["eng"]
            r = eng.search(SearchQuery(text="", limit=2000, audit=False))
            hidden = [x for x in r if x.visibility == "oculto"]
            allr = eng.search(SearchQuery(text="", limit=2000, include_hidden=True, audit=False))
            return not hidden and len(allr) > len(r), f"{len(r)} visíveis, {len(allr) - len(r)} ocultos por defeito"

        def s_classification():
            conn = state["conn"]
            inst = conn.execute("SELECT COUNT(*) FROM documents WHERE is_institutional=1").fetchone()[0]
            bad = conn.execute("SELECT COUNT(*) FROM document_labels WHERE label IN ('GIM','CIG')").fetchone()[0]
            return inst >= 2 and bad == 0, f"{inst} contributos institucionais GIN/DGII-GIN"

        def s_comments():
            conn = state["conn"]
            n = conn.execute("SELECT COUNT(*) FROM segments WHERE kind IN ('comentario','resposta','anotacao_pdf',"
                             "'nota_celula')").fetchone()[0]
            rev = conn.execute("SELECT COUNT(*) FROM segments WHERE kind IN ('insercao','eliminacao')").fetchone()[0]
            return n >= 5 and rev >= 1, f"{n} comentários e respostas, {rev} alterações registadas"

        def s_relations():
            r = state["r"]
            rel = RelationFinder(state["conn"]).related(r[0].document_id) if r else []
            return True, f"{len(rel)} relação(ões) para o primeiro resultado"

        def s_new_doc():
            p = work / "novo.docx"
            p.write_bytes(build_docx(blocks=[("p", ["[EXEMPLO FICTÍCIO] Nota sobre cabos submarinos e espectro."])]))
            a = analyse_new_document(str(p), state["eng"], state["eng"].taxonomy, Classifier(cfg.load_patterns()))
            return a is not None, "documento novo analisado sem ser acrescentado à biblioteca"

        def s_export():
            sheet = build_theme_sheet(state["eng"], "espectro")
            (work / "ficha.html").write_text(sheet_to_html(sheet), "utf-8")
            n = results_to_csv(state["r"], str(work / "resultados.csv"))
            return (work / "ficha.html").stat().st_size > 500, f"ficha temática e CSV ({n} linhas)"

        def s_backup():
            conn = state["conn"]
            p = backups.create(cfg, conn)
            b = backups.verify(p)
            rep = backups.restore(cfg, p, close=conn.close)
            state["conn"] = c2 = db.connect(cfg.db_path)
            n = c2.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            return b.ok and rep.safety_copy is not None and n == b.documents, \
                f"cópia verificada e reposta ({n} documentos)"

        def s_integrity():
            problems = db.integrity_report(state["conn"])
            return not problems, "; ".join(problems) or "base de dados e índice de texto íntegros"

        def s_tmp():
            left = [x for x in tempfiles.leftovers(cfg.tmp_dir) if not x.startswith("kh_autoteste")]
            return not left, "sem ficheiros temporários por eliminar" if not left else ", ".join(left)

        for name, fn in (("Geração de dados fictícios", s_generate), ("Indexação e reindexação incremental", s_index),
                         ("Pesquisa", s_search), ("Filtro de autoria", s_authorship),
                         ("Classificação institucional GIN/DGII-GIN", s_classification),
                         ("Comentários e alterações", s_comments), ("Relações entre documentos", s_relations),
                         ("Análise de documento novo", s_new_doc), ("Ficha temática e exportação", s_export),
                         ("Cópia de segurança, verificação e reposição", s_backup),
                         ("Integridade da base de dados", s_integrity), ("Ficheiros temporários", s_tmp)):
            if not step(name, fn) and name in ("Geração de dados fictícios", "Indexação e reindexação incremental"):
                break
        soffice = find_soffice()
        check("LibreOffice (formatos antigos .doc, .xls, .ppt)", bool(soffice), soffice or "não encontrado",
              mandatory=False)
        check("Tesseract (OCR de digitalizações)", bool(ocr.tessdata_dir()), ocr.status(), mandatory=False)
        from .services.sync_folders import detect
        svc = detect(default_home())
        check("Pasta de dados fora de pastas sincronizadas", not svc,
              f"{default_home()} parece estar sincronizada ({svc})" if svc else str(default_home()), mandatory=False)
        net = [e for e in _NET if "AF_UNIX" not in e["detalhe"] and not _local(e["detalhe"])]
        blocked = list(security.BLOCKED[blocked_before:])
        check("Sem comunicações de rede", not net and not blocked,
              f"{len(net)} tentativa(s) registada(s), {len(blocked)} bloqueada(s)"
              + (": " + (blocked or [n["detalhe"] for n in net])[0] if net or blocked else ""))
    finally:
        if not guard_was_installed:
            security.remove_network_guard()
        tempfile.tempdir = old_tmp[0]
        for k, v in old_tmp[1].items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        conn = state.get("conn")
        if conn is not None:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
    home = default_home()
    result = {
        "aplicacao": "Knowledge Hub", "versao": __version__, "python": sys.version.split()[0],
        "sistema": platform.platform(), "executavel": sys.executable, "congelado": bool(getattr(sys, "frozen", False)),
        "administrador": _is_admin(), "pasta_de_dados_do_utilizador": str(home),
        "modo_portatil": bool(getattr(sys, "frozen", False)) and home == Path(sys.executable).resolve().parent / "dados",
        "pasta_de_teste": str(work), "duracao_s": round(time.time() - t_start, 1),
        "verificacoes": checks,
        "aprovado": all(c["resultado"] == "aprovado" for c in checks if c["obrigatoria"]),
        "nota": "Autoteste apenas com dados fictícios. A pasta de dados do utilizador não foi alterada.",
    }
    if report_path:
        Path(report_path).write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
    if not keep:
        shutil.rmtree(work, ignore_errors=True)
    return result


def main(argv: list[str]) -> int:
    report = None
    if "--relatorio" in argv:
        i = argv.index("--relatorio")
        report = argv[i + 1] if i + 1 < len(argv) else None
    res = run(report, keep="--manter" in argv)
    try:
        if sys.stdout is not None:
            for c in res["verificacoes"]:
                print(f"[{c['resultado']}] {c['verificacao']}: {c['detalhe']}")
            print("AUTOTESTE " + ("APROVADO" if res["aprovado"] else "REPROVADO"))
    except Exception:  # noqa: BLE001
        pass
    return 0 if res["aprovado"] else 1
