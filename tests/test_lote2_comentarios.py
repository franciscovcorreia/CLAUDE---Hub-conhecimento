"""Lote 2: comentários Word com âncoras em vários parágrafos, respostas a respostas e texto movido."""
from knowledge_hub.demo.ooxml_builders import build_docx
from knowledge_hub.extractors import docx


def _doc(tmp_path, **kw):
    p = tmp_path / "c.docx"
    p.write_bytes(build_docx(**kw))
    return docx.extract(str(p))


def test_ancora_em_varios_paragrafos_preserva_separacao(tmp_path):
    d = _doc(tmp_path, blocks=[
        ("p", ["Introdução. ", ("cs", "1"), "Primeiro parágrafo comentado."]),
        ("p", ["Segundo parágrafo comentado."]),
        ("p", ["Terceiro, só em parte", ("ce", "1"), " e resto fora."])],
        comments=[{"id": "1", "author": "Laura Henriques", "initials": "LH", "date": "2024-01-01T10:00:00Z",
                   "text": "Rever estes parágrafos."}])
    c = [s for s in d.segments if s.kind == "comentario"][0]
    assert c.anchor_text.split("\n") == ["Primeiro parágrafo comentado.", "Segundo parágrafo comentado.",
                                         "Terceiro, só em parte"]
    assert "comentado.Segundo" not in c.anchor_text and "e resto fora" not in c.anchor_text
    assert c.extra["paragrafos_ancora"] == 3


def test_respostas_a_respostas_formam_conversa(tmp_path):
    d = _doc(tmp_path, blocks=[("p", ["Texto ", ("c", "1", "da proposta"), "."])], comments=[
        {"id": "1", "author": "Laura Henriques", "initials": "LH", "date": "2024-01-01T10:00:00Z", "text": "Pergunta."},
        {"id": "2", "author": "João Duque", "initials": "JD", "date": "2024-01-02T10:00:00Z", "text": "Resposta.",
         "parent": "1"},
        {"id": "3", "author": "Laura Henriques", "initials": "LH", "date": "2024-01-03T10:00:00Z",
         "text": "Réplica à resposta.\nCom segundo parágrafo.", "parent": "2"}])
    seg = {s.ref: s for s in d.segments if s.kind in ("comentario", "resposta")}
    assert seg["c1"].kind == "comentario" and seg["c2"].parent_ref == "c1" and seg["c3"].parent_ref == "c2"
    assert {seg[r].extra["conversa"] for r in seg} == {"c1"}
    assert [seg[r].extra["nivel"] for r in ("c1", "c2", "c3")] == [0, 1, 2]
    assert seg["c3"].anchor_text == "da proposta"  # herdada da conversa
    assert seg["c3"].text == "Réplica à resposta.\nCom segundo parágrafo."
    assert "nível 2" in seg["c3"].location


def test_ciclo_de_respostas_nao_bloqueia(tmp_path):
    from knowledge_hub.extractors.docx import _comments  # noqa: F401  (estrutura validada abaixo)
    d = _doc(tmp_path, blocks=[("p", [("c", "1", "x")])], comments=[
        {"id": "1", "author": "A", "date": "2024-01-01T10:00:00Z", "text": "um", "parent": "2"},
        {"id": "2", "author": "B", "date": "2024-01-01T10:00:00Z", "text": "dois", "parent": "1"}])
    assert len([s for s in d.segments if s.kind in ("comentario", "resposta")]) == 2


def test_texto_movido_nao_e_duplicado(tmp_path):
    d = _doc(tmp_path, blocks=[
        ("p", ["Início. ", ("mvfrom", "João Duque", "2024-01-01T10:00:00Z", "Frase deslocada.")]),
        ("p", ["Fim. ", ("mvto", "João Duque", "2024-01-01T10:00:00Z", "Frase deslocada.")])])
    moved = [s for s in d.segments if "movido" in s.location]
    assert len(moved) == 1 and moved[0].kind == "insercao" and moved[0].extra["movimento"]
    body = " ".join(s.text for s in d.segments if s.kind == "corpo")
    assert body.count("Frase deslocada.") == 1


def test_conversa_completa_na_pesquisa(config, conn, tmp_path):
    from knowledge_hub.core.taxonomy import Taxonomy
    from knowledge_hub.indexing.library import Library
    from knowledge_hub.indexing.service import IndexService
    from knowledge_hub.search.engine import SearchEngine, SearchQuery
    root = tmp_path / "R"
    root.mkdir()
    (root / "conversa.docx").write_bytes(build_docx(
        blocks=[("p", ["[EXEMPLO FICTÍCIO] Texto ", ("c", "1", "sobre cabos submarinos"), "."])], comments=[
            {"id": "1", "author": "Laura Henriques", "date": "2024-01-01T10:00:00Z", "text": "Pergunta inicial."},
            {"id": "2", "author": "João Duque", "date": "2024-01-02T10:00:00Z", "text": "Primeira resposta.",
             "parent": "1"},
            {"id": "3", "author": "Laura Henriques", "date": "2024-01-03T10:00:00Z", "text": "Réplica sobre amarração.",
             "parent": "2"}]))
    Library(conn).add_folder(str(root))
    IndexService(config).run()
    eng = SearchEngine(conn, Taxonomy(config.load_taxonomy()), {a["id"]: a for a in config.load_authors()})
    hit = [r for r in eng.search(SearchQuery(text="amarração")) if r.kind == "resposta"][0]
    conv = eng.thread(hit.segment_id)
    assert [t["text"] for t in conv] == ["Pergunta inicial.", "Primeira resposta.", "Réplica sobre amarração."]
    assert [t["depth"] for t in conv] == [0, 1, 2]
