"""Pesquisa, filtros, autoria autorizada, documentos institucionais e rastreabilidade."""
import os

import pytest

from knowledge_hub.config import base_taxonomy
from knowledge_hub.core.taxonomy import Taxonomy
from knowledge_hub.search.engine import QueryParseError, SearchQuery, build_match, facet_values


def s(indexed, text="", **kw):
    return indexed["engine"].search(SearchQuery(text=text, **kw))


def test_relatorio_da_indexacao_de_demonstracao(indexed):
    r = indexed["report"]
    assert r.errors == 1  # o ficheiro danificado, de propósito
    assert any("Danificado" in p for p, _ in r.error_list)
    names = {x[0] for x in indexed["conn"].execute("SELECT name FROM files")}
    assert "EXEMPLO_Rascunho_a_excluir.txt" not in names  # subpasta excluída
    # sobreposição Pasta_A / Pasta_A/5G: cada ficheiro uma vez
    paths = [x[0] for x in indexed["conn"].execute("SELECT path FROM files")]
    assert len(paths) == len(set(paths))


def test_sinonimos_pt_en(indexed):
    res = s(indexed, "data centres")
    texts = " ".join(r.quote for r in res)
    assert "centros de dados" in texts and "data centers" in texts.lower()
    res2 = s(indexed, "centros de dados")
    assert {r.segment_id for r in res} == {r.segment_id for r in res2}


def test_acentos_e_maiusculas_indiferentes(indexed):
    a = {r.segment_id for r in s(indexed, "Licenças Locais")}
    b = {r.segment_id for r in s(indexed, "LICENCAS locais")}
    assert a == b and a


def test_radicais_formas_flexionadas(indexed):
    assert any("redes" in r.quote for r in s(indexed, "rede"))


def test_frase_exata_exclusao_e_ou(indexed):
    res = s(indexed, '"partilha de espectro"')
    assert any(r.kind == "insercao" and r.author_display == "Paulo Serra" for r in res)
    assert all("U-space" not in r.quote for r in s(indexed, "drones -U-space"))
    assert len(s(indexed, "5G OU satélites")) >= len(s(indexed, "satélites"))


def test_pesquisa_invalida(indexed):
    with pytest.raises(QueryParseError):
        s(indexed, "-apenas")


def test_autores_nao_autorizados_ocultos_por_defeito(indexed):
    texts = [r.quote for r in s(indexed, "leilões espectro")]
    assert not any("autor não autorizado" in t for t in texts)
    assert not any(r.author_raw == "Ricardo Exemplo" for r in s(indexed, "leilões"))
    hidden = s(indexed, "leilões", include_hidden=True)
    assert any(r.author_raw == "Ricardo Exemplo" and "não autorizado" in r.author_display for r in hidden)


def test_autoria_desconhecida_oculta_por_defeito(indexed):
    assert s(indexed, "computação quântica") == [] or all(
        r.author_status == "autorizado" for r in s(indexed, "computação quântica"))
    assert any("computação quântica" in r.quote for r in s(indexed, "computação quântica", include_hidden=True))
    # comentário "Utilizador" não aparece
    assert not any(r.author_raw == "Utilizador" for r in s(indexed, "ZLT"))


def test_autor_externo_comentario_autorizado_visivel(indexed):
    res = s(indexed, "IRIS²")
    assert any(r.author_display == "Laura Henriques" and r.kind == "comentario" for r in res)
    # o corpo do relatório de autor externo não aparece
    assert not any("constelações em órbita baixa" in r.quote for r in s(indexed, "constelações"))


def test_documento_institucional_sem_autor_individual(indexed):
    res = s(indexed, "U-space")
    inst = [r for r in res if r.filename.startswith("EXEMPLO_Contributo_DGII-GIN")]
    assert inst and all(r.author_display == "Autoria individual não identificada" for r in inst)
    assert all(r.visibility == "institucional" and "DGII-GIN" in r.labels for r in inst)
    assert any("autoria individual não está identificada" in j for j in inst[0].justification)


def test_rastreabilidade_completa(indexed):
    res = s(indexed, "duração dos direitos de utilização")
    r = next(x for x in res if x.kind == "comentario")
    assert r.author_display == "João Duque" and r.author_role == "autor_comentario"
    assert r.comment_date == "2026-02-18T11:00:00Z"
    assert r.doc_created == "2026-02-10T09:00:00Z" and r.file_mtime
    assert r.anchor_text == "direitos de utilização de frequências"
    assert "3.2 Direitos de utilização" in r.section and r.page == 2 and r.page_approx
    assert r.filename == "EXEMPLO_Contributos_GIN_Consulta_Espectro_26GHz.docx"
    assert all(os.path.isabs(p) and os.path.exists(p) for p in r.paths)
    root = str(indexed["root"])
    assert any(p.startswith(root) and "Nivel_6" in p for p in r.paths)
    assert r.duplicates == 0 and len(r.paths) == 2  # cópia idêntica noutra pasta
    assert r.justification and r.relevance_label in ("alta", "média", "baixa")


def test_distincao_de_papeis_de_autoria(indexed):
    roles = {r.kind: r.author_role for r in s(indexed, "partilha de espectro")}
    assert roles.get("insercao") == "autor_alteracao"
    assert roles.get("corpo") == "autor_documento"
    e = s(indexed, "estações de amarração", kinds=["email_corpo"])
    assert e and e[0].author_role == "remetente"


def test_filtros_combinados(indexed):
    assert all(r.family == "pdf" for r in s(indexed, "espectro", families=["pdf"]))
    assert all(r.kind == "comentario" for r in s(indexed, "", kinds=["comentario"]))
    assert {r.author_display for r in s(indexed, "", authors=["joao_duque"])} == {"João Duque"}
    assert all("GIN" in r.labels for r in s(indexed, "", labels=["GIN"]))
    res = s(indexed, "", themes=["cabos_submarinos"])
    assert res and all(any(t[0] == "cabos_submarinos" for t in r.themes) for r in res)
    res = s(indexed, "", entities=["BEREC"])
    assert res and all("BEREC" in r.entities for r in res)
    res = s(indexed, "", date_from="2026-02-01", date_to="2026-02-28", kinds=["comentario", "resposta"])
    assert res and all(r.comment_date[:7] == "2026-02" for r in res)
    assert all(r.relevance >= 50 for r in s(indexed, "", min_relevance=50))


def test_filtro_por_pasta(indexed):
    conn = indexed["conn"]
    fid = conn.execute("SELECT id FROM folders WHERE path LIKE '%Pasta_B_Contributos'").fetchone()[0]
    res = s(indexed, "", folder_ids=[fid])
    assert res and all("Pasta_B_Contributos" in (r.paths[0] if r.paths else "") for r in res)


def test_anexo_de_email_rastreavel(indexed):
    res = s(indexed, "resiliência das rotas")
    r = next(x for x in res if x.filename == "EXEMPLO_Nota_Cabos_Submarinos.docx")
    assert r.attachment_of.endswith("EXEMPLO_Email_Cabos_Submarinos.eml")
    assert r.author_display == "Francisco Correia"


def test_agrupamento_de_duplicados(indexed):
    res = s(indexed, "sandboxes de IA noutros Estados-Membros")
    r = [x for x in res if x.kind == "comentario"]
    # O mesmo comentário existe em vários ficheiros: ou o conteúdo é idêntico (um documento com vários
    # caminhos) ou é outro documento com a mesma citação (agrupada como duplicado).
    assert len(r) == 1 and (r[0].duplicates >= 1 or len(r[0].paths) >= 2)


def test_expressao_fts_segura():
    t = Taxonomy(base_taxonomy())
    expr, _ = build_match('x" OR 1=1; DROP TABLE', t)
    assert "DROP" not in expr.upper() or '"drop"' in expr
    expr, terms = build_match("cabos submarinos", t)
    assert "submarine cables" in expr


def test_facetas(indexed):
    f = facet_values(indexed["conn"])
    rotulos = {l for l, _ in f["labels"]}
    assert "GIN" in rotulos and not ({"GIM", "CIG"} & rotulos)
    assert any(e == "BEREC" for e, _ in f["entities"])


def test_contexto_e_conversa(indexed):
    eng = indexed["engine"]
    r = next(x for x in s(indexed, "prazo de 15 anos") if x.kind == "resposta")
    thread = eng.thread(r.segment_id)
    assert [t["kind"] for t in thread][:2] == ["comentario", "resposta"]
    body = next(x for x in s(indexed, "obrigações de cobertura proporcionais"))
    assert eng.context(body.segment_id)


def test_filtro_por_documento_e_ordenacao_por_data(indexed):
    res = s(indexed, "", document="Matriz_Comentarios")
    assert res and all("Matriz_Comentarios" in r.filename for r in res)
    recent = s(indexed, "", kinds=["comentario", "resposta"], sort="data_recente")
    dates = [r.comment_date[:19] for r in recent if r.comment_date]
    assert dates == sorted(dates, reverse=True)
    old = s(indexed, "", kinds=["comentario", "resposta"], sort="data_antiga")
    assert [r.comment_date[:19] for r in old if r.comment_date] == sorted(dates)


def test_relacao_entre_mensagens_da_mesma_conversa(indexed):
    eng = indexed["engine"]
    r = next(x for x in s(indexed, "proteção física dos cabos submarinos"))
    msgs = eng.thread_messages(r.document_id)
    titles = [m["title"] for m in msgs]
    assert len(msgs) == 2 and titles[0].startswith("Contributos GIN") and titles[1].startswith("RE:")
