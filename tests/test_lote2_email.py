"""Lote 2: texto reencaminhado ou citado de terceiros em mensagens de correio."""
from email.message import EmailMessage

from knowledge_hub.extractors.email_common import body_segments, quoted_blocks

FWD = """Caros colegas,

Reencaminho a mensagem abaixo para conhecimento.

Cumprimentos,
FC

---------- Forwarded message ---------
De: Ricardo Exemplo <ricardo@exemplo.invalid>
Date: seg., 3/02/2025 às 10:00
Subject: Proposta sobre satélites
To: Francisco Correia <fc@exemplo.invalid>

A nossa empresa propõe a abertura imediata da faixa dos 2 GHz.

Segundo parágrafo do terceiro.
"""

REPLY = """Concordo com a proposta e sugiro acrescentar a toolbox 5G.

Em 3 de fevereiro de 2025, 10:00, Laura Henriques <lh@exemplo.invalid> escreveu:
> A transposição da NIS2 exige rever a segurança das redes.
>
> Cumprimentos
"""

OUTLOOK = """Segue o meu comentário.

________________________________
De: Ana Exemplo
Enviada: 2 de fevereiro de 2025 09:00
Para: Equipa
Assunto: Nota

Texto da Ana, que não é da equipa.
"""


def test_reencaminhado_separa_texto_proprio_e_de_terceiro():
    segs, _ = body_segments(FWD, "Francisco Correia <fc@exemplo.invalid>", "2025-02-03", "Fwd: Proposta")
    own = [s for s in segs if s.kind == "email_corpo"]
    quoted = [s for s in segs if s.kind == "email_citado"]
    assert [s.text for s in own] == ["Reencaminho a mensagem abaixo para conhecimento."]
    assert all("2 GHz" not in s.text for s in own)
    assert len(quoted) == 2 and all(s.author == "Ricardo Exemplo" for s in quoted)
    assert quoted[0].extra["tipo_citacao"] == "reencaminhado" and quoted[0].extra["verificado"] is False
    assert "texto reencaminhado" in quoted[0].location and "não verificado" in quoted[0].location
    assert not any("Subject:" in s.text or "To:" in s.text for s in quoted)


def test_resposta_com_citacao_identifica_autor_indicado():
    b = quoted_blocks(REPLY.split("\n\n", 1)[1])
    assert b[0]["autor"] == "Laura Henriques" and "NIS2" in b[0]["texto"]
    segs, _ = body_segments(REPLY, "João Duque <jd@exemplo.invalid>", "2025-02-04", "RE: NIS2")
    assert segs[0].kind == "email_corpo" and segs[0].author.startswith("João Duque")


def test_cabecalho_outlook():
    segs, _ = body_segments(OUTLOOK, "Francisco Correia", "2025-02-03", "RE: Nota")
    q = [s for s in segs if s.kind == "email_citado"]
    assert q and q[0].author == "Ana Exemplo" and q[0].extra["data_indicada"].startswith("2 de fevereiro")


def test_texto_citado_nunca_visivel_por_defeito(config, conn, tmp_path):
    from knowledge_hub.core.taxonomy import Taxonomy
    from knowledge_hub.indexing.library import Library
    from knowledge_hub.indexing.service import IndexService
    from knowledge_hub.search.engine import SearchEngine, SearchQuery
    root = tmp_path / "R"
    root.mkdir()
    for name, body in (("fwd.eml", FWD), ("reply.eml", REPLY)):
        m = EmailMessage()
        m["From"] = "Francisco Correia <fc@exemplo.invalid>"
        m["To"] = "equipa@exemplo.invalid"
        m["Subject"] = "Fwd: teste"
        m["Date"] = "Mon, 03 Feb 2025 12:00:00 +0000"
        m.set_content("[EXEMPLO FICTÍCIO]\n\n" + body)
        (root / name).write_bytes(m.as_bytes())
    Library(conn).add_folder(str(root))
    IndexService(config).run()
    eng = SearchEngine(conn, Taxonomy(config.load_taxonomy()), {a["id"]: a for a in config.load_authors()})
    assert not eng.search(SearchQuery(text="faixa dos 2 GHz"))           # terceiro não autorizado
    assert not eng.search(SearchQuery(text="transposição NIS2"))         # autora autorizada, mas não verificada
    hidden = eng.search(SearchQuery(text="faixa dos 2 GHz", include_hidden=True))
    assert hidden and hidden[0].author_display == "Ricardo Exemplo (indicado no texto citado; não verificado; não autorizado)"
    shown = eng.search(SearchQuery(text="reencaminho"))
    assert shown and shown[0].visibility == "autorizado"
    prov = {r[0] for r in conn.execute("SELECT provenance FROM documents")}
    assert "Contributo coletivo" not in prov
