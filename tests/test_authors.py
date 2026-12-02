from knowledge_hub.config import DEFAULT_GENERIC_AUTHORS, default_authors
from knowledge_hub.core.authors import AUTORIZADO, DESCONHECIDO, NAO_AUTORIZADO, AuthorRegistry
from knowledge_hub.core.text import name_key


def reg(**kw):
    return AuthorRegistry(default_authors(), DEFAULT_GENERIC_AUTHORS, **kw)


def test_normalizacao_de_nomes():
    assert name_key("  João   DUQUE ") == "joao duque"
    assert name_key("Margarida Mendonça") == name_key("margarida mendonca")
    assert name_key("Luís_Manica") == "luis manica"


def test_variantes_de_acentos_maiusculas_e_espacos():
    r = reg()
    for raw in ["João Duque", "joao duque", "JOÃO  DUQUE", " Joao Duque ", "Duque, João"]:
        m = r.match(raw)
        assert m.status == AUTORIZADO and m.author_id == "joao_duque", raw


def test_email_com_nome_e_parenteses():
    r = reg()
    assert r.match("Francisco Correia <fc@exemplo.invalid>").author_id == "francisco_correia"
    assert r.match("Paulo Serra (ANACOM)").author_id == "paulo_serra"


def test_iniciais_so_quando_configuradas_e_exatas():
    r = reg()
    assert r.match("PG").author_id == "paulo_golar"
    assert r.match("P.G.").author_id == "paulo_golar"
    assert r.match("FC").method == "iniciais configuradas"
    # Sem iniciais configuradas: não se associa
    assert r.match("MF").status == NAO_AUTORIZADO
    assert r.match("LH").status == NAO_AUTORIZADO
    # iniciais em minúsculas ou dentro de texto não são aceites
    assert r.match("pg").status != AUTORIZADO
    assert r.match("PG Consultores").status == NAO_AUTORIZADO


def test_nomes_genericos_sao_autoria_desconhecida():
    r = reg()
    for raw in ["", None, "Utilizador", "Windows User", "Microsoft Office User", "ANACOM", "Unknown Author"]:
        assert r.match(raw).status == DESCONHECIDO, raw


def test_autor_nao_autorizado_nunca_e_atribuido():
    r = reg()
    m = r.match("Ricardo Exemplo")
    assert m.status == NAO_AUTORIZADO and m.author_id is None
    assert r.match("Paulo").status == NAO_AUTORIZADO  # nome incompleto não basta
    assert r.match("Carlos").status == NAO_AUTORIZADO


def test_nomes_intermedios_configuravel():
    # desligada por defeito (decisão D3); só ativa por opção expressa
    assert reg(allow_middle_names=True).match("Francisco Vieira Correia").author_id == "francisco_correia"
    assert reg().match("Francisco Vieira Correia").status == NAO_AUTORIZADO


def test_grupo_dgii_gin():
    r = reg()
    for raw in ["DGII-GIN", "dgii gin", "DGII/GIN"]:
        m = r.match(raw)
        assert m.author_id == "dgii_gin" and m.kind == "grupo"


def test_lista_editavel():
    authors = default_authors() + [{"id": "nova", "name": "Pessoa Nova", "kind": "pessoa", "aliases": ["P. Nova"],
                                    "initials": [], "emails": ["pn@exemplo.invalid"]}]
    r = AuthorRegistry(authors, DEFAULT_GENERIC_AUTHORS)
    assert r.match("P. Nova").author_id == "nova"
    assert r.match("Alguém <pn@exemplo.invalid>").author_id == "nova"
    r2 = AuthorRegistry([a for a in default_authors() if a["id"] != "carlos_costa"], DEFAULT_GENERIC_AUTHORS)
    assert r2.match("Carlos Costa").status == NAO_AUTORIZADO


def test_lista_em_yaml_editavel_sem_alterar_codigo(tmp_path):
    from knowledge_hub.config import Config
    cfg = Config(tmp_path)
    assert cfg.authors_path.name == "author_allowlist.yaml"
    authors = cfg.load_authors()
    assert {a["name"] for a in authors} >= {"Paulo Golar", "DGII-GIN", "Margarida Mendonça"}
    text = cfg.authors_path.read_text("utf-8").replace("variantes: []\n  iniciais: [PG]",
                                                        "variantes: [P. Golar]\n  iniciais: [PG]", 1)
    cfg.authors_path.write_text(text, "utf-8")
    r = AuthorRegistry(cfg.load_authors(), DEFAULT_GENERIC_AUTHORS)
    assert r.match("P. Golar").author_id == "paulo_golar"


def test_migracao_da_lista_json_antiga(tmp_path):
    import json
    from knowledge_hub.config import Config
    (tmp_path / "autores.json").write_text(json.dumps({"authors": [
        {"id": "x", "name": "Pessoa X", "kind": "pessoa", "aliases": [], "initials": [], "emails": []}]}), "utf-8")
    cfg = Config(tmp_path)
    assert [a["name"] for a in cfg.load_authors()] == ["Pessoa X"]


def test_dgii_gin_e_grupo_e_nao_contributo_individual(config, conn, tmp_path):
    from knowledge_hub.demo.ooxml_builders import build_docx
    from knowledge_hub.indexing.library import Library
    from knowledge_hub.indexing.service import IndexService
    from knowledge_hub.core.taxonomy import Taxonomy
    from knowledge_hub.search.engine import SearchEngine, SearchQuery
    (tmp_path / "R").mkdir()
    (tmp_path / "R" / "nota.docx").write_bytes(build_docx(core={"creator": "DGII-GIN"}, blocks=[
        ("p", ["[EXEMPLO FICTÍCIO] Nota interna sobre a faixa dos 26 GHz."])]))
    Library(conn).add_folder(str(tmp_path / "R"))
    IndexService(config).run()
    row = conn.execute("SELECT visibility, author_kind FROM segments WHERE text LIKE '%26 GHz%'").fetchone()
    assert row["visibility"] == "institucional" and row["author_kind"] == "grupo"
    eng = SearchEngine(conn, Taxonomy(config.load_taxonomy()), {a["id"]: a for a in config.load_authors()})
    r = eng.search(SearchQuery(text="26 GHz"))[0]
    assert "identificação de grupo" in r.author_display
    assert eng.search(SearchQuery(text="26 GHz", authors=["francisco_correia"])) == []
