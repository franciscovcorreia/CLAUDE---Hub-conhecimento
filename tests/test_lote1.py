"""Regressão do lote 1 da auditoria 0.3.0 (decisões D1 a D4 e problemas críticos/altos)."""
import json
import logging
from pathlib import Path

import pytest

from knowledge_hub.config import Settings, default_authors, DEFAULT_GENERIC_AUTHORS
from knowledge_hub.core.authors import AuthorRegistry
from knowledge_hub.core.classify import Classifier
from knowledge_hub.core.taxonomy import Taxonomy
from knowledge_hub.demo.benchmark import FILLER
from knowledge_hub.demo.ooxml_builders import build_docx
from knowledge_hub.indexing.library import Library
from knowledge_hub.indexing.service import IndexService
from knowledge_hub.search.engine import SearchEngine, SearchQuery
from knowledge_hub.services.related import analyse_new_document
from knowledge_hub.services.relations import RelationFinder
from knowledge_hub.services.theme_sheet import build_theme_sheet, results_to_csv, sheet_to_html

EXTERNO = "Ricardo Exemplo"


@pytest.fixture()
def lib(config, conn, tmp_path):
    root = tmp_path / "R"
    root.mkdir()
    text = "[EXEMPLO FICTÍCIO] Posição sobre constelações de satélites LEO e espectro. " + FILLER * 20
    # GIN com autor individual identificado e NÃO autorizado
    (root / "Contributos_GIN_satelites_externo.docx").write_bytes(build_docx(
        core={"title": "Contributos GIN sobre satélites", "creator": EXTERNO}, blocks=[("p", [text])]))
    # GIN com autoria verdadeiramente desconhecida (campo vazio)
    (root / "Contributos_GIN_satelites_sem_autor.docx").write_bytes(build_docx(
        core={"title": "Contributos GIN sobre satélites e IRIS²", "creator": ""},
        blocks=[("p", ["[EXEMPLO FICTÍCIO] As constelações de satélites LEO e o programa IRIS² exigem coordenação. "
                       + FILLER * 20])]))
    # documento de autor autorizado sobre o mesmo tema (para relações)
    (root / "nota_satelites_FC.docx").write_bytes(build_docx(
        core={"title": "Nota sobre satélites", "creator": "Francisco Correia"},
        blocks=[("p", ["[EXEMPLO FICTÍCIO] As constelações de satélites LEO e o espectro exigem coordenação. "
                       + FILLER * 3])]))
    Library(conn).add_folder(str(root))
    IndexService(config).run()
    eng = SearchEngine(conn, Taxonomy(config.load_taxonomy()), {a["id"]: a for a in config.load_authors()})
    return eng


def _names(results):
    return {r.filename for r in results}


# ---------------------------------------------------------------- D1 (crítico)
def test_d1_gin_de_autor_nao_autorizado_excluido_da_pesquisa_normal(lib):
    res = lib.search(SearchQuery(text="constelações de satélites"))
    assert "Contributos_GIN_satelites_externo.docx" not in _names(res)
    docs = lib.search_documents(SearchQuery(text="constelações de satélites"))
    assert "Contributos_GIN_satelites_externo.docx" not in {d.filename for d in docs}


def test_d1_autoria_desconhecida_continua_na_categoria_institucional(lib):
    res = [r for r in lib.search(SearchQuery(text="IRIS²")) if r.filename == "Contributos_GIN_satelites_sem_autor.docx"]
    assert res and all(r.visibility == "institucional" for r in res)
    assert all(r.author_display == "Autoria individual não identificada" for r in res)


def test_d1_autor_conhecido_nunca_passa_a_nao_identificado(lib, conn):
    res = lib.search(SearchQuery(text="constelações de satélites", include_hidden=True))
    ext = [r for r in res if r.filename == "Contributos_GIN_satelites_externo.docx"]
    assert ext and all(r.visibility == "oculto" for r in ext)
    assert all("não identificada" not in r.author_display for r in ext)
    row = conn.execute("SELECT is_institutional, class_confidence FROM documents WHERE title LIKE '%satélites' "
                       "AND meta_author=?", (EXTERNO,)).fetchone()
    assert row["is_institutional"] == 1  # a classificação mantém-se; só a apresentação é excluída


def test_d1_aplicado_a_fichas_relacoes_analise_e_painel(lib, conn, tmp_path, config):
    sheet = build_theme_sheet(lib, "espaco_satelite")
    assert "Contributos_GIN_satelites_externo.docx" not in {d.filename for d in sheet.documents}
    assert "Contributos_GIN_satelites_externo.docx" not in sheet_to_html(sheet)
    fc = conn.execute("SELECT document_id FROM files WHERE name='nota_satelites_FC.docx'").fetchone()[0]
    ext = conn.execute("SELECT document_id FROM files WHERE name='Contributos_GIN_satelites_externo.docx'").fetchone()[0]
    assert ext not in {r.document_id for r in RelationFinder(conn).related(fc)}
    p = tmp_path / "novo.docx"
    p.write_bytes(build_docx(blocks=[("p", ["[EXEMPLO FICTÍCIO] Consulta sobre constelações de satélites LEO."])]))
    a = analyse_new_document(str(p), lib, lib.taxonomy, Classifier(config.load_patterns()))
    assert "Contributos_GIN_satelites_externo.docx" not in _names(a.related)
    assert "Contributos_GIN_satelites_externo.docx" not in {d.filename for d in a.documents}
    # indicador do painel: só documentos prioritários com conteúdo visível
    from knowledge_hub.ui.page_home import PRIORITY_VISIBLE_SQL
    n = conn.execute(PRIORITY_VISIBLE_SQL).fetchone()[0]
    assert n == 1


# ---------------------------------------------------------------- D2
def test_d2_exportacoes_nunca_incluem_autoria_nao_autorizada_ou_desconhecida(lib, tmp_path):
    res = lib.search(SearchQuery(text="satélites", include_hidden=True))
    assert any(r.visibility == "oculto" for r in res)  # a opção mostra-os no ecrã
    p = tmp_path / "x.csv"
    n = results_to_csv(res, str(p))
    text = p.read_text("utf-8-sig")
    assert EXTERNO not in text and "não autorizado" not in text
    assert n == sum(1 for r in res if r.visibility != "oculto")


# ---------------------------------------------------------------- D3
def test_d3_nomes_intermedios_desligados_por_defeito():
    assert Settings().allow_middle_names is False
    r = AuthorRegistry(default_authors(), DEFAULT_GENERIC_AUTHORS)
    assert r.match("Carlos da Costa").status == "nao_autorizado"
    assert r.match("Francisco Vieira Correia").status == "nao_autorizado"
    assert r.match("Francisco Correia").status == "autorizado"


# ---------------------------------------------------------------- D4
def test_d4_historico_de_pesquisas_desativado_por_defeito(config, conn, caplog):
    assert Settings().record_search_history is False
    eng = SearchEngine(conn, Taxonomy(config.load_taxonomy()), {})
    with caplog.at_level(logging.DEBUG):
        eng.search(SearchQuery(text="pesquisa confidencial xyz"))
    assert conn.execute("SELECT COUNT(*) FROM search_audit").fetchone()[0] == 0
    assert "pesquisa confidencial xyz" not in caplog.text


def test_d4_historico_ativavel_e_eliminavel(config, conn):
    from knowledge_hub.search.engine import clear_search_history
    eng = SearchEngine(conn, Taxonomy(config.load_taxonomy()), {}, record_history=True)
    eng.search(SearchQuery(text="teste"))
    assert conn.execute("SELECT COUNT(*) FROM search_audit").fetchone()[0] == 1
    assert clear_search_history(conn) == 1
    assert conn.execute("SELECT COUNT(*) FROM search_audit").fetchone()[0] == 0


# ---------------------------------------------------------------- classificação (alto)
@pytest.mark.parametrize("fn,title,body", [
    ("Agenda_GIN_2025.docx", "Agenda", "1. Ponto de situação dos contributos GIN. 2. Diversos. "),
    ("Ata_reuniao_GIN.docx", "Ata", "Recomendações: rever o calendário. Proposta de alteração da ordem de trabalhos. "),
    ("Ata da reunião GIN.docx", "Ata da reunião", "Contributo GIN aprovado. Recomendações: enviar. "),
    ("Lista_presencas_GIN.docx", "Lista de presenças", "Presentes: GIN, DGII-GIN. Contributos. "),
])
def test_agendas_e_atas_nao_sao_contributos(fn, title, body):
    text = body + "Texto técnico. " * 120
    c = Classifier().classify(filename=fn, title=title, first_text=text, full_text=text, word_count=len(text.split()))
    assert not c.is_institutional and c.confidence in (None, "não confirmada")
    assert "Contributo autónomo" not in c.categories


@pytest.mark.parametrize("fn,title", [
    ("Contributos_GIN_Agenda_Digital.docx", "Contributos GIN sobre a Agenda Digital europeia"),
    ("Contributo_GIN_dados.docx", "Contributo GIN sobre o Data Act"),
])
def test_titulos_com_agenda_que_sao_contributos_mantem_classificacao(fn, title):
    text = "Texto técnico. " * 120
    c = Classifier().classify(filename=fn, title=title, full_text=text, word_count=360)
    assert c.is_institutional and c.confidence == "forte"


# ---------------------------------------------------------------- correio (médio)
def test_email_sem_indicacao_de_codificacao_preserva_acentos(tmp_path):
    from knowledge_hub.extractors import extract_file
    p = tmp_path / "m.eml"
    p.write_bytes("From: Francisco Correia <fc@exemplo.invalid>\nSubject: Satélites e espectro\n"
                  "Date: Tue, 01 Apr 2025 10:00:00 +0000\n\n[EXEMPLO FICTÍCIO]\n\nOs satélites LEO e a "
                  "coordenação de espectro são prioritários.\n".encode("utf-8"))
    d = extract_file(str(p), ".eml")
    body = " ".join(s.text for s in d.segments)
    assert "satélites LEO e a coordenação" in body and "�" not in body
    assert d.title == "Satélites e espectro"
    p2 = tmp_path / "m2.eml"
    p2.write_bytes("From: X <x@exemplo.invalid>\nSubject: Nota\n\nInformação técnica sobre ligações.\n".encode("cp1252"))
    assert "Informação técnica sobre ligações" in " ".join(s.text for s in extract_file(str(p2), ".eml").segments)


# ---------------------------------------------------------------- dependências (médio)
def test_sem_dependencias_de_ia_nao_autorizadas():
    import importlib.metadata as md
    import re
    reqs = " ".join(md.requires("pymupdf") or [])
    assert "onnxruntime" not in reqs
    root = Path(__file__).resolve().parents[1]
    assert re.search(r'"pymupdf>=1\.24,<2"', (root / "pyproject.toml").read_text("utf-8"))
    assert "pymupdf>=1.24,<2" in (root / "requirements.txt").read_text("utf-8")


def test_d3_d4_definicoes_antigas_migradas_para_valores_seguros(tmp_path):
    from knowledge_hub.config import Config
    (tmp_path / "definicoes.json").write_text(json.dumps({"allow_middle_names": True, "workers": 2}), "utf-8")
    cfg = Config(tmp_path)
    assert cfg.settings.allow_middle_names is False and cfg.settings.record_search_history is False
    assert cfg.settings.workers == 2  # restantes definições preservadas
    assert json.loads((tmp_path / "definicoes.json").read_text("utf-8"))["settings_version"] >= 2


def test_d1_indice_antigo_corrigido_ao_arrancar(lib, conn, config):
    pytest.importorskip("PySide6.QtWidgets")
    # simular um índice criado com a regra antiga (0.3.0): GIN de autor não autorizado visível
    conn.execute("UPDATE segments SET visibility='institucional' WHERE author_raw=?", (EXTERNO,))
    assert lib.search(SearchQuery(text="constelações de satélites", audit=False))
    from knowledge_hub.ui.common import AppContext
    ctx = AppContext(config)
    names = {r.filename for r in ctx.engine.search(SearchQuery(text="constelações de satélites"))}
    assert "Contributos_GIN_satelites_externo.docx" not in names
