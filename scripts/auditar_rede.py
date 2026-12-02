"""Auditoria de comunicações: executa um ciclo completo de utilização com dados fictícios e regista,
através dos eventos de auditoria do Python (PEP 578), todas as tentativas de ligação de rede, resolução
de nomes e execução de processos externos.

Utilização (também em Windows):
    python scripts/auditar_rede.py [--sem-bloqueio] [--saida relatorio.json]

Não substitui uma auditoria de rede ao nível do sistema operativo (por exemplo, firewall ou Process Monitor),
mas cobre todo o código Python da aplicação e das bibliotecas que usam o módulo socket.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

EVENTS: list[dict] = []
WATCH = {"socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr",
         "socket.bind", "urllib.Request", "http.client.connect", "ftplib.connect", "smtplib.connect",
         "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.startfile", "webbrowser.open"}
_stage = ["arranque"]


def hook(event, args):
    if event in WATCH:
        try:
            detail = repr(args)[:300]
        except Exception:  # noqa: BLE001
            detail = "?"
        EVENTS.append({"fase": _stage[0], "evento": event, "detalhe": detail})


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sem-bloqueio", action="store_true", help="não instalar o bloqueio de rede da aplicação")
    ap.add_argument("--saida", default=None)
    a = ap.parse_args(argv)
    sys.addaudithook(hook)
    from knowledge_hub import security
    if not a.sem_bloqueio:
        security.install_network_guard()
    from knowledge_hub.config import Config
    from knowledge_hub.core.classify import Classifier
    from knowledge_hub.core.taxonomy import Taxonomy
    from knowledge_hub.demo.generate import generate
    from knowledge_hub.demo.ooxml_builders import build_docx
    from knowledge_hub.indexing.library import Library
    from knowledge_hub.indexing.service import IndexService
    from knowledge_hub.search.engine import SearchEngine, SearchQuery
    from knowledge_hub.services.related import analyse_new_document
    from knowledge_hub.services.relations import RelationFinder
    from knowledge_hub.services.theme_sheet import build_theme_sheet, results_to_csv, sheet_to_html
    from knowledge_hub.storage import db

    work = Path(tempfile.mkdtemp(prefix="kh_rede_"))
    times = {}

    def stage(name):
        _stage[0] = name
        times[name] = time.time()

    stage("geração de dados fictícios")
    root = generate(work / "dados")
    cfg = Config(work / "home")
    cfg.settings.workers = 1  # no mesmo processo, para que todos os eventos sejam registados
    cfg.settings.backup_before_indexing = True
    conn = db.connect(cfg.db_path)
    lib = Library(conn)
    for sub in ("Pasta_A_Inovacao", "Pasta_B_Contributos", "Pasta_C_Consultas_Publicas"):
        lib.add_folder(str(root / sub))
    stage("indexação (extração, OCR, conversão de formatos antigos)")
    rep = IndexService(cfg).run()
    stage("reindexação incremental e cópia de segurança")
    IndexService(cfg).run()
    eng = SearchEngine(conn, Taxonomy(cfg.load_taxonomy()), {x["id"]: x for x in cfg.load_authors()})
    stage("pesquisa e expansão")
    r1 = eng.search(SearchQuery(text="cabos submarinos"))
    eng.search(SearchQuery(text="drones"))
    eng.search_documents(SearchQuery(text="direitos de utilização de frequências"))
    stage("relações entre documentos")
    if r1:
        RelationFinder(conn).related(r1[0].document_id)
    stage("fichas temáticas e exportações")
    sheet = build_theme_sheet(eng, "espectro")
    (work / "ficha.html").write_text(sheet_to_html(sheet), "utf-8")
    results_to_csv(r1, str(work / "r.csv"))
    stage("análise de documento novo")
    p = work / "novo.docx"
    p.write_bytes(build_docx(blocks=[("p", ["[EXEMPLO FICTÍCIO] Consulta sobre cabos submarinos e espectro."])]))
    analyse_new_document(str(p), eng, eng.taxonomy, Classifier(cfg.load_patterns()))
    stage("fim")
    net = [e for e in EVENTS if e["evento"].startswith(("socket", "urllib", "http", "ftplib", "smtplib", "webbrowser"))]
    procs = [e for e in EVENTS if e["evento"] in ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn")]
    result = {
        "python": sys.version.split()[0], "plataforma": sys.platform, "bloqueio_ativo": not a.sem_bloqueio,
        "indexacao": {"indexados": rep.indexed, "erros": rep.errors, "parciais": rep.partial},
        "eventos_de_rede": net, "processos_externos": procs,
        "resumo": {"tentativas_de_rede": len(net), "processos_externos": len(procs),
                   "executaveis": sorted({e["detalhe"].split(",")[0] for e in procs})},
    }
    print(json.dumps(result["resumo"], ensure_ascii=False, indent=1))
    print("Indexação:", result["indexacao"])
    for e in net[:20]:
        print("REDE:", e["fase"], e["evento"], e["detalhe"])
    if a.saida:
        Path(a.saida).write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
    return result


if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    main()
