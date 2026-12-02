"""Análise de documentos novos: procura de contributos históricos relacionados."""
from knowledge_hub.core.classify import Classifier
from knowledge_hub.demo.ooxml_builders import build_docx
from knowledge_hub.services.related import analyse_new_document


def test_documento_novo_encontra_contributos_relacionados(indexed, tmp_path):
    p = tmp_path / "novo_projeto_regulamento.docx"
    p.write_bytes(build_docx(core={"title": "Projeto de consulta sobre infraestruturas submarinas"}, blocks=[
        ("p", ["[EXEMPLO FICTÍCIO] A Comissão Europeia lança uma consulta sobre cabos submarinos, estações de "
               "amarração e a resiliência da conectividade internacional. Os cabos submarinos são críticos."])]))
    cfg = indexed["config"]
    a = analyse_new_document(str(p), indexed["engine"], indexed["engine"].taxonomy, Classifier(cfg.load_patterns()))
    assert any(t[0] == "cabos_submarinos" for t in a.themes)
    assert "cabos submarinos" in [fold_t.lower() for fold_t in a.key_terms]
    assert a.related, "devia encontrar contributos históricos"
    assert any("cabos submarinos" in r.quote.lower() or "amarração" in r.quote for r in a.related)
    assert all(r.visibility in ("autorizado", "institucional") for r in a.related)
    assert "Comissão Europeia" in a.entities
    # o ficheiro analisado não é acrescentado ao índice
    assert indexed["conn"].execute("SELECT COUNT(*) FROM files WHERE name=?", (p.name,)).fetchone()[0] == 0
