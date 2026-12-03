"""Avaliação da recuperação documental com a biblioteca sintética (dados fictícios).

Mede, por pesquisa: precisão@10, recall@10, F1, falsos positivos (documentos proibidos ou irrelevantes no
top 10) e duplicações; e a classificação institucional e de contributos autónomos.

Compatível com a versão 0.2.0 e posteriores, para comparar motores:
    python scripts/avaliar_pesquisa.py --saida resultados.json
    PYTHONPATH=<checkout v0.2.0>/src python scripts/avaliar_pesquisa.py --saida antes.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

K = 10


def code_for(path: str, files: dict[str, str]) -> str | None:
    p = path.replace("\\", "/")
    for code, rel in files.items():
        if p.endswith("/" + rel):
            return code
    return None


def ranked_docs(engine, text: str, files) -> tuple[list[str], int]:
    """Lista ordenada de códigos de documentos e número de duplicações na lista de resultados."""
    if hasattr(engine, "search_documents"):
        from knowledge_hub.search.engine import SearchQuery
        hits = engine.search_documents(SearchQuery(text=text, limit=200))
        seq = []
        for h in hits:
            for p in h.paths:
                c = code_for(p, files)
                if c:
                    seq.append(c)
                    break
    else:
        from knowledge_hub.search.engine import SearchQuery
        res = engine.search(SearchQuery(text=text, limit=200))
        seq = []
        for r in res:
            for p in list(r.paths) + list(getattr(r, "duplicate_paths", [])):
                c = code_for(p, files)
                if c:
                    seq.append(c)
    out = []
    for c in seq:
        if c in out:
            continue
        out.append(c)
    # duplicação: conteúdo idêntico (mesmo SHA-256) apresentado em mais de uma posição do top-K
    shas, dup = [], 0
    for c in out[:K]:
        row = engine.conn.execute("SELECT sha256 FROM files WHERE path LIKE ?",
                                  ("%" + files[c].replace("/", os.sep),)).fetchone()
        sha = row[0] if row else c
        if sha in shas:
            dup += 1
        shas.append(sha)
    return out, dup


def evaluate(data_dir: Path) -> dict:
    import knowledge_hub
    from knowledge_hub.config import Config
    from knowledge_hub.core.taxonomy import Taxonomy
    from knowledge_hub.indexing.library import Library
    from knowledge_hub.indexing.service import IndexService
    from knowledge_hub.search.engine import SearchEngine
    from knowledge_hub.storage import db

    truth = json.loads((data_dir / "verdade.json").read_text("utf-8"))
    files = truth["files"]
    home = Path(tempfile.mkdtemp(prefix="kh_aval_"))
    cfg = Config(home)
    cfg.settings.workers = 1
    cfg.settings.backup_before_indexing = False
    conn = db.connect(cfg.db_path)
    Library(conn).add_folder(str(data_dir / "EXEMPLO_Avaliacao"))
    report = IndexService(cfg).run()
    engine = SearchEngine(conn, Taxonomy(cfg.load_taxonomy()), {a["id"]: a for a in cfg.load_authors()})
    per_query = {}
    tot = {"tp": 0, "fp": 0, "fn": 0, "forbidden": 0, "groups": 0, "groups_hit": 0, "dup": 0}
    p5s, r5s = [], []
    for q, spec in truth["queries"].items():
        docs, dup = ranked_docs(engine, q, files)
        top = docs[:K]
        groups = spec["relevant"]
        rel_codes = {c for g in groups for c in g}
        hit_groups = [g for g in groups if any(c in top for c in g)]
        tp = sum(1 for c in top if c in rel_codes)
        forbidden = [c for c in top if c in spec.get("forbidden", [])]
        fp = len(top) - tp
        precision = tp / len(top) if top else 0.0
        recall = len(hit_groups) / len(groups) if groups else 1.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        top5 = docs[:5]
        p5 = sum(1 for c in top5 if c in rel_codes) / len(top5) if top5 else 0.0
        r5 = len([g for g in groups if any(c in top5 for c in g)]) / len(groups) if groups else 1.0
        p5s.append(p5)
        r5s.append(r5)
        tot["dup"] += dup
        per_query[q] = {"top": top, "precision": round(precision, 3), "recall": round(recall, 3),
                        "precision@5": round(p5, 3), "recall@5": round(r5, 3), "duplicados": dup,
                        "f1": round(f1, 3), "false_positives": [c for c in top if c not in rel_codes],
                        "missed": [g for g in groups if g not in hit_groups], "forbidden_shown": forbidden}
        tot["tp"] += tp
        tot["fp"] += fp
        tot["forbidden"] += len(forbidden)
        tot["groups"] += len(groups)
        tot["groups_hit"] += len(hit_groups)
    macro_p = sum(v["precision"] for v in per_query.values()) / len(per_query)
    macro_r = sum(v["recall"] for v in per_query.values()) / len(per_query)
    macro_f1 = sum(v["f1"] for v in per_query.values()) / len(per_query)

    # classificação
    rows = conn.execute("SELECT d.id, d.class_confidence, d.is_institutional, f.path FROM documents d "
                        "JOIN files f ON f.document_id=d.id").fetchall()
    by_code = {}
    for r in rows:
        c = code_for(r["path"], files)
        if c:
            by_code[c] = (r["class_confidence"], bool(r["is_institutional"]))
    inst_truth = truth["institutional"]
    tp = sum(1 for c, v in inst_truth.items() if v and by_code.get(c, (None, False))[1])
    fp = sum(1 for c, v in inst_truth.items() if not v and by_code.get(c, (None, False))[1])
    fn = sum(1 for c, v in inst_truth.items() if v and not by_code.get(c, (None, False))[1])
    detected = {"forte", "provável", "possível", "alta", "média", "baixa"}
    auto_truth = truth["autonomous"]
    atp = sum(1 for c, v in auto_truth.items() if v and by_code.get(c, (None,))[0] in detected)
    afp = sum(1 for c, v in auto_truth.items() if not v and by_code.get(c, (None,))[0] in detected)
    afn = sum(1 for c, v in auto_truth.items() if v and by_code.get(c, (None,))[0] not in detected)

    def prf(tp, fp, fn):
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        return {"precision": round(p, 3), "recall": round(r, 3),
                "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0, "tp": tp, "fp": fp, "fn": fn}

    conn.close()
    return {
        "versao": getattr(knowledge_hub, "__version__", "?"),
        "indexacao": {"indexados": report.indexed, "erros": report.errors},
        "pesquisa": {"macro_precisao@5": round(sum(p5s) / len(p5s), 3), "macro_recall@5": round(sum(r5s) / len(r5s), 3),
                     "duplicados_top10": tot["dup"],
                     "falsos_negativos_grupos": tot["groups"] - tot["groups_hit"],
                     "macro_precisao@10": round(macro_p, 3), "macro_recall@10": round(macro_r, 3),
                     "macro_f1": round(macro_f1, 3), "falsos_positivos_top10": tot["fp"],
                     "documentos_proibidos_mostrados": tot["forbidden"],
                     "grupos_relevantes_encontrados": f"{tot['groups_hit']}/{tot['groups']}"},
        "classificacao_institucional": prf(tp, fp, fn),
        "contributos_autonomos": prf(atp, afp, afn),
        "classificacao_por_documento": {c: by_code.get(c) for c in sorted(set(inst_truth) | set(auto_truth))},
        "por_pesquisa": per_query,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dados", default=None, help="pasta com EXEMPLO_Avaliacao e verdade.json")
    ap.add_argument("--saida", default=None)
    ap.add_argument("--conjunto", default="afinacao", choices=["afinacao", "validacao", "independente", "sem_sigla", "final"])
    a = ap.parse_args(argv)
    if a.dados:
        data = Path(a.dados)
    else:
        from knowledge_hub.demo.benchmark import generate
        data = Path(tempfile.mkdtemp(prefix="kh_bench_"))
        generate(data, a.conjunto)
    res = evaluate(data)
    s = res["pesquisa"]
    print(f"Versão {res['versao']}: P@5={s['macro_precisao@5']} R@5={s['macro_recall@5']} "
          f"P@10={s['macro_precisao@10']} R@10={s['macro_recall@10']} dup={s['duplicados_top10']} "
          f"F1={s['macro_f1']} FP={s['falsos_positivos_top10']} proibidos={s['documentos_proibidos_mostrados']} "
          f"grupos={s['grupos_relevantes_encontrados']}")
    print("Institucional:", res["classificacao_institucional"])
    print("Autónomos:", res["contributos_autonomos"])
    for q, v in res["por_pesquisa"].items():
        print(f"  {q!r}: P={v['precision']} R={v['recall']} top={v['top']} falta={v['missed']} "
              f"proibidos={v['forbidden_shown']}")
    if a.saida:
        Path(a.saida).write_text(json.dumps(res, ensure_ascii=False, indent=2), "utf-8")
    return res


if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    main()
