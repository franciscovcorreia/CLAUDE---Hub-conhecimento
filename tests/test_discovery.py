"""Descoberta avançada: expansão tipada, pesquisa por documento, relações, fichas e métricas de qualidade."""
import csv
import json
import sys
from pathlib import Path

from knowledge_hub.search.engine import SearchQuery
from knowledge_hub.services.relations import RelationFinder
from knowledge_hub.services.theme_sheet import build_theme_sheet, results_to_csv, sheet_to_html


def codes(bench, results):
    out = []
    for r in results:
        for p in r.paths:
            for c, rel in bench["truth"]["files"].items():
                if p.replace("\\", "/").endswith(rel) and c not in out:
                    out.append(c)
    return out


def test_expansao_por_proximidade_encontra_terminologia_diferente(bench):
    res = bench["engine"].search(SearchQuery(text="drones"))
    assert "D06" in codes(bench, res)
    r = next(x for x in res if x.filename == "Parecer_tecnico_UAS.docx")
    assert r.origin == "proximidade" and "UAS" in r.expansion_reason and "Drones" in r.expansion_reason
    assert r.justification[0] == r.expansion_reason


def test_conceito_especifico_nao_e_alargado_quando_ha_resultados(bench):
    res = bench["engine"].search(SearchQuery(text="partilha de espectro"))
    assert {r.origin for r in res} == {"direto"}
    assert bench["engine"].last_strategy == [s for s in bench["engine"].last_strategy if s["nivel"] == "direto"]


def test_expansao_pode_ser_desligada_e_fica_registada(bench):
    conn = bench["conn"]
    bench["engine"].record_history = True  # o histórico só é guardado quando o utilizador o ativa (D4)
    n0 = conn.execute("SELECT COUNT(*) FROM search_audit").fetchone()[0]
    assert bench["engine"].search(SearchQuery(text="drones", expand="nunca")) == []
    bench["engine"].search(SearchQuery(text="drones"))
    row = conn.execute("SELECT query, strategy, expanded_count FROM search_audit ORDER BY id DESC LIMIT 1").fetchone()
    assert conn.execute("SELECT COUNT(*) FROM search_audit").fetchone()[0] == n0 + 2
    assert row["query"] == "drones" and row["expanded_count"] >= 1
    assert [s["nivel"] for s in json.loads(row["strategy"])] == ["direto", "proximidade"]
    bench["engine"].record_history = False


def test_frase_entre_aspas_nao_e_alargada(bench):
    assert all(r.origin == "direto" for r in bench["engine"].search(SearchQuery(text='"drones"')))


def test_pesquisa_por_documento_com_termos_em_seccoes_diferentes(bench):
    eng = bench["engine"]
    assert eng.search(SearchQuery(text="leilão 700 MHz obrigações de cobertura", expand="nunca")) == []
    hits = eng.search_documents(SearchQuery(text="leilão 700 MHz obrigações de cobertura"))
    assert hits and hits[0].filename == "Relatorio_anual_2019.docx"
    assert "secções diferentes" in hits[0].reasons[0] and len(hits[0].segments) >= 2


def test_documento_institucional_nao_sobe_sem_relacao_com_a_pesquisa(bench):
    hits = bench["engine"].search_documents(SearchQuery(text="espectro"))
    names = [h.filename for h in hits]
    assert names.index("Contributos_GIN_metaverso.docx") > names.index("resposta_questionario.pdf")


def test_relacoes_versao_referencia_conversa(bench):
    rf = RelationFinder(bench["conn"])
    did = bench["doc_id"]
    v = {r.document_id: r for r in rf.related(did("D09a"))}
    assert v[did("D09b")].type == "versao"
    refs = {r.document_id: r for r in rf.related(did("D10"))}
    assert refs[did("D11")].type == "referencia" and any("BoR (24) 123" in x for x in refs[did("D11")].reasons)
    conv = {r.document_id: r for r in rf.related(did("D16a"))}
    assert conv[did("D16b")].type == "conversa"


def test_relacoes_nao_mostram_documentos_ocultos(bench):
    rf = RelationFinder(bench["conn"])
    did = bench["doc_id"]
    rel = {r.document_id for r in rf.related(did("D04"))}
    assert did("D12") not in rel and did("D19") not in rel  # autor não autorizado / desconhecido
    rel_all = {r.document_id for r in rf.related(did("D04"), include_hidden=True)}
    assert did("D12") in rel_all or did("D19") in rel_all


def test_classificacao_explicada_com_categorias(bench):
    conn, did = bench["conn"], bench["doc_id"]
    row = conn.execute("SELECT class_confidence, class_categories, class_explanation, is_institutional FROM documents "
                       "WHERE id=?", (did("D20"),)).fetchone()
    assert row["is_institutional"] == 1 and "GIN" in json.loads(row["class_categories"])
    assert "perguntas e respostas" in row["class_explanation"]
    row = conn.execute("SELECT class_confidence, class_categories FROM documents WHERE id=?", (did("D21"),)).fetchone()
    assert row["class_confidence"] == "possível" and "Contributo autónomo" in json.loads(row["class_categories"])
    row = conn.execute("SELECT class_confidence FROM documents WHERE id=?", (did("D23"),)).fetchone()
    assert row["class_confidence"] in (None, "não confirmada")  # ata com GIN no cabeçalho


def test_ficha_tematica_so_com_conteudo_visivel(bench, tmp_path):
    sheet = build_theme_sheet(bench["engine"], "espectro")
    assert sheet.definition and sheet.concepts and sheet.years
    assert all(r.visibility in ("autorizado", "institucional") for r in sheet.contributions)
    assert not any("Ricardo Exemplo" in a for a, _ in sheet.authors)
    html = sheet_to_html(sheet)
    assert "Ficha temática: Espectro radioelétrico" in html and "Ricardo Exemplo" not in html
    assert "não representa uma posição institucional" in html


def test_exportacao_csv_respeita_regras_de_autoria(bench, tmp_path):
    res = bench["engine"].search(SearchQuery(text="partilha de espectro"))
    p = tmp_path / "r.csv"
    assert results_to_csv(res, str(p)) == len(res)
    rows = list(csv.reader(p.open(encoding="utf-8-sig"), delimiter=";"))
    assert rows[0][0] == "Citação" and len(rows) == len(res) + 1
    assert "Ricardo Exemplo" not in p.read_text("utf-8-sig")


def test_metricas_de_qualidade_minimas(tmp_path):
    """Regressão: as métricas medidas não podem piorar (ver docs/AVALIACAO_PESQUISA.md)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import avaliar_pesquisa
    from knowledge_hub.demo.benchmark import generate
    generate(tmp_path / "a", "afinacao")
    r = avaliar_pesquisa.evaluate(tmp_path / "a")
    assert r["pesquisa"]["macro_recall@10"] >= 0.95 and r["pesquisa"]["macro_precisao@10"] >= 0.9
    assert r["pesquisa"]["documentos_proibidos_mostrados"] == 0
    assert r["classificacao_institucional"]["f1"] == 1.0 and r["contributos_autonomos"]["f1"] == 1.0
    generate(tmp_path / "v", "validacao")
    v = avaliar_pesquisa.evaluate(tmp_path / "v")
    assert v["pesquisa"]["macro_recall@10"] >= 0.8 and v["pesquisa"]["documentos_proibidos_mostrados"] == 0
