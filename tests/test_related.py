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


def test_analise_completa_documentos_comentarios_divergencias(bench, tmp_path):
    from knowledge_hub.services.related import stance
    p = tmp_path / "nova_proposta.docx"
    p.write_bytes(build_docx(blocks=[("p", [
        "[EXEMPLO FICTÍCIO] A ANACOM discorda da obrigatoriedade da partilha de espectro proposta pela Comissão; "
        "a partilha de espectro não deve ser imposta aos operadores."])]))
    cfg = bench["config"]
    a = analyse_new_document(str(p), bench["engine"], bench["engine"].taxonomy, Classifier(cfg.load_patterns()))
    assert a.documents and any(h.filename == "resposta_questionario.pdf" for h in a.documents)
    assert a.comparisons and a.comparisons[0][1]  # parágrafos do documento novo associados ao tema
    assert all(r.visibility in ("autorizado", "institucional") for _, _, hist in a.comparisons for r in hist)
    assert any(st == "apoio" for _, st, _ in a.divergences)  # formulações históricas de sentido diferente
    assert stance("A equipa discorda.") == "oposição"
    assert stance("Recomenda-se a adoção.") == "apoio"
    assert not any("Ricardo Exemplo" in x for x, _ in a.authors)


def test_indexacao_de_ficheiro_avulso_so_com_autorizacao(config, conn, tmp_path):
    from knowledge_hub.indexing.library import Library
    from knowledge_hub.indexing.service import IndexService
    p = tmp_path / "avulso.docx"
    p.write_bytes(build_docx(core={"creator": "Paulo Serra"}, blocks=[("p", ["[EXEMPLO FICTÍCIO] Texto avulso 6G."])]))
    assert conn.execute("SELECT COUNT(*) FROM files").fetchone()[0] == 0
    fid = Library(conn).add_file(str(p))
    IndexService(config).run(folder_ids=[fid])
    assert conn.execute("SELECT status FROM files WHERE name='avulso.docx'").fetchone()[0] == "indexado"
    assert Library(conn).add_file(str(p)) == fid
