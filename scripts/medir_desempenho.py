"""Medição de desempenho com bibliotecas sintéticas de dimensão crescente (dados fictícios).

    python scripts/medir_desempenho.py 100 1000 5000

Mede: tempo de geração, de indexação (primeira e incremental sem alterações), de retoma, de pesquisa
(média de várias pesquisas), tamanho da base de dados e memória máxima.
"""
from __future__ import annotations

import json
import os
import random
import resource
import sys
import tempfile
import threading
import time
from pathlib import Path

WORDS = ("espectro faixa frequências leilão cobertura operadores rede 5G 6G satélite cabos submarinos estações "
         "amarração centros dados nuvem drones veículos conectados inteligência artificial agentes sandbox "
         "regulação europeia consulta pública contributo parecer cibersegurança quântica metaverso "
         "infraestruturas resiliência interferências harmonização licenciamento").split()
AUTHORS = ["Francisco Correia", "João Duque", "Paulo Serra", "Ricardo Exemplo", "", "Laura Henriques"]


def make_library(root: Path, n: int, seed: int = 7) -> None:
    from knowledge_hub.demo.ooxml_builders import build_docx
    rnd = random.Random(seed)
    for i in range(n):
        d = root / f"pasta_{i % 20:02d}" / f"sub_{i % 7}" / f"nivel_{i % 3}"
        d.mkdir(parents=True, exist_ok=True)
        paras = [" ".join(rnd.choice(WORDS) for _ in range(rnd.randint(25, 70))) + "." for _ in range(rnd.randint(3, 12))]
        if i % 3 == 0:
            (d / f"nota_{i}.txt").write_text("[EXEMPLO FICTÍCIO]\n\n" + "\n\n".join(paras), "utf-8")
        else:
            comments = []
            blocks = [("p", ["[EXEMPLO FICTÍCIO]"])] + [("p", [p]) for p in paras]
            if i % 2 == 0:
                blocks.append(("p", ["Ver ", ("c", "1", "este ponto"), "."]))
                comments = [{"id": "1", "author": rnd.choice(AUTHORS) or "Utilizador", "initials": "X",
                             "date": "2024-01-01T10:00:00Z", "text": " ".join(rnd.choice(WORDS) for _ in range(15))}]
            title = f"Contributos GIM {i}" if i % 50 == 0 else f"Documento {i}"
            (d / f"doc_{i}.docx").write_bytes(build_docx(core={"title": title, "creator": rnd.choice(AUTHORS)},
                                                          blocks=blocks, comments=comments))


def rss_mb() -> int:
    self_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    kids_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return int(max(self_kb, kids_kb) / 1024)


def measure(n: int) -> dict:
    from knowledge_hub.config import Config
    from knowledge_hub.core.taxonomy import Taxonomy
    from knowledge_hub.indexing.library import Library
    from knowledge_hub.indexing.service import IndexService
    from knowledge_hub.search.engine import SearchEngine, SearchQuery
    from knowledge_hub.storage import db

    work = Path(tempfile.mkdtemp(prefix=f"kh_perf_{n}_"))
    t = time.time()
    make_library(work / "lib", n)
    gen = time.time() - t
    cfg = Config(work / "home")
    cfg.settings.backup_before_indexing = False
    conn = db.connect(cfg.db_path)
    Library(conn).add_folder(str(work / "lib"))
    svc = IndexService(cfg)
    # interrupção a meio e retoma
    ev = threading.Event()
    half = max(1, n // 2)
    t = time.time()
    r1 = svc.run(cancel=ev, progress=lambda ph, d, tot, m: ev.set() if ph == "indexação" and d >= half else None)
    t_first_part = time.time() - t
    t = time.time()
    r2 = svc.resume()
    t_resume = time.time() - t
    t = time.time()
    r3 = svc.run()
    t_incr = time.time() - t
    eng = SearchEngine(conn, Taxonomy(cfg.load_taxonomy()), {a["id"]: a for a in cfg.load_authors()})
    queries = ["espectro", "cabos submarinos", "drones", "agentes de IA", "leilão cobertura", '"centros de dados"',
               "satélite OU quântica", "consulta pública parecer"]
    t = time.time()
    counts = [len(eng.search(SearchQuery(text=q, audit=False))) for q in queries]
    t_search = (time.time() - t) / len(queries)
    t = time.time()
    [eng.search_documents(SearchQuery(text=q, audit=False)) for q in queries[:4]]
    t_docsearch = (time.time() - t) / 4
    segs = conn.execute("SELECT COUNT(*) FROM segments").fetchone()[0]
    files = conn.execute("SELECT COUNT(*) FROM files WHERE status='indexado'").fetchone()[0]
    conn.close()
    size = sum(f.stat().st_size for f in (work / "home").glob("knowledge_hub.sqlite3*"))
    return {"documentos": n, "indexados": files, "segmentos": segs, "geracao_s": round(gen, 1),
            "indexacao_total_s": round(t_first_part + t_resume, 1),
            "documentos_por_segundo": round(files / max(0.1, t_first_part + t_resume), 1),
            "interrompida_em": r1.indexed + r1.reused, "retoma_s": round(t_resume, 1),
            "incremental_sem_alteracoes_s": round(t_incr, 2), "pesquisa_media_ms": round(t_search * 1000),
            "pesquisa_documentos_media_ms": round(t_docsearch * 1000), "resultados": counts,
            "base_de_dados_mb": round(size / 1e6, 1), "memoria_max_mb": rss_mb(),
            "processos": svc._workers(n), "erros": r1.errors + r2.errors + r3.errors}


if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    out = []
    for n in [int(x) for x in sys.argv[1:]] or [100]:
        r = measure(n)
        print(json.dumps(r, ensure_ascii=False))
        out.append(r)
