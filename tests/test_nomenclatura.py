"""Versão 0.4.0: nomenclatura institucional (apenas GIN e DGII-GIN), proveniência e abrangência temática."""
import json

import yaml

from knowledge_hub.config import Config
from knowledge_hub.core.taxonomy import Taxonomy
from knowledge_hub.demo.benchmark import FILLER
from knowledge_hub.demo.ooxml_builders import build_docx
from knowledge_hub.indexing.analysis import PROVENANCES
from knowledge_hub.indexing.library import Library
from knowledge_hub.indexing.service import IndexService
from knowledge_hub.search.engine import SearchEngine, SearchQuery
from knowledge_hub.storage import db


def _engine(cfg, conn):
    return SearchEngine(conn, Taxonomy(cfg.load_taxonomy()), {a["id"]: a for a in cfg.load_authors()})


def _index(cfg, conn, root):
    Library(conn).add_folder(str(root))
    IndexService(cfg).run()


def test_migracao_da_base_de_dados_remove_gim_e_cig(tmp_path):
    path = tmp_path / "antiga.sqlite3"
    conn = db.connect(path)
    rows = [(1, '["GIM"]', 1, None), (2, '["GIN"]', 1, None), (3, '["CIG"]', 1, "confirmado"), (4, '["GIM", "GIN"]', 1, None)]
    for i, labels, inst, override in rows:
        conn.execute("INSERT INTO documents(id, sha256, labels, is_institutional, class_confidence, class_override) "
                     "VALUES (?,?,?,?,?,?)", (i, f"h{i}", labels, inst, "forte", override))
        for lab in json.loads(labels):
            conn.execute("INSERT INTO document_labels VALUES (?,?)", (i, lab))
        conn.execute("INSERT INTO document_labels VALUES (?, 'institucional')", (i,))
    conn.execute("UPDATE meta SET value='3' WHERE key='schema_version'")
    conn.close()
    conn = db.connect(path)  # a abertura aplica a migração
    labels = {r[0] for r in conn.execute("SELECT DISTINCT label FROM document_labels")}
    assert not ({"GIM", "CIG"} & labels)
    inst = {r[0]: r[1] for r in conn.execute("SELECT id, is_institutional FROM documents")}
    assert inst == {1: 0, 2: 1, 3: 1, 4: 1}  # o 3 foi confirmado manualmente: a decisão é preservada
    assert json.loads(conn.execute("SELECT labels FROM documents WHERE id=4").fetchone()[0]) == ["GIN"]
    assert conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0] == str(db.SCHEMA_VERSION)
    conn.close()


def test_migracao_das_configuracoes_do_utilizador(tmp_path):
    cfg = Config(tmp_path)
    pat = cfg.load_patterns()
    pat["grupos"] += [{"rotulo": "GIM", "institucional": True, "ambiguo": False, "expressoes": ["GIM"]},
                      {"rotulo": "CIG", "institucional": True, "ambiguo": True, "expressoes": ["CIG"]},
                      {"rotulo": "GTX", "institucional": True, "ambiguo": False, "expressoes": ["GTX"]}]
    pat["tipos_documentais"].append({"tipo": "resposta_consulta", "designacao": "Resposta a consulta pública",
                                     "peso": 2, "frases": ["consulta publica"], "regex": []})
    pat["tipos_documentais"][0]["frases"].append("frase aprovada pelo utilizador")
    cfg.save_patterns(pat)
    tax = cfg.load_taxonomy()
    tax["themes"].append({"id": "consultas", "label": "Consultas públicas", "concepts": [["consulta pública"]]})
    tax["themes"][0].setdefault("related", []).append("consultas")
    cfg.save_taxonomy(tax)
    cfg.save_settings()
    s = json.loads(cfg.settings_path.read_text("utf-8"))
    s["settings_version"] = 2
    cfg.settings_path.write_text(json.dumps(s), "utf-8")

    cfg = Config(tmp_path)
    new = cfg.load_patterns()
    assert [g["rotulo"] for g in new["grupos"]] == ["DGII-GIN", "GIN", "GTX"]
    assert "resposta_consulta" not in {t["tipo"] for t in new["tipos_documentais"]}
    assert "frase aprovada pelo utilizador" in new["tipos_documentais"][0]["frases"]
    tax = cfg.load_taxonomy()
    assert "consultas" not in {t["id"] for t in tax["themes"]}
    assert all("consultas" not in t.get("related", []) for t in tax["themes"])
    backup = cfg.patterns_path.with_suffix(".anterior-0.3.yaml")
    assert "GIM" in backup.read_text("utf-8")  # versão anterior guardada
    assert cfg.settings.settings_version >= 3


def test_taxonomia_por_defeito_sem_consultas_e_com_subtemas(tmp_path):
    cfg = Config(tmp_path)
    tax = cfg.load_taxonomy()
    assert "consultas" not in {t["id"] for t in tax["themes"]}
    tax["themes"].append({"id": "espectro_mmwave", "label": "Ondas milimétricas", "parent": "espectro",
                          "concepts": [["ondas milimétricas", "mmWave"]]})
    cfg.save_taxonomy(tax)
    raw = yaml.safe_load(cfg.taxonomy_path.read_text("utf-8"))
    assert any(t.get("tema_pai") == "espectro" for t in raw["temas"])
    t = Taxonomy(cfg.load_taxonomy())
    assert "espectro_mmwave" in t.descendants("espectro")


def test_proveniencias_distinguidas(indexed):
    conn = indexed["conn"]
    prov = {r[0]: r[1] for r in conn.execute(
        "SELECT f.name, d.provenance FROM documents d JOIN files f ON f.document_id=d.id")}
    assert set(prov.values()) <= set(PROVENANCES)
    assert prov["EXEMPLO_Contributo_DGII-GIN_Drones.docx"] == "Contributo institucional (DGII-GIN)"
    assert prov["EXEMPLO_Contributo_5G_Standalone_GIN.pdf"] == "Contributo institucional (GIN)"
    # cabeçalho DGII-GIN: a identificação mais específica prevalece
    assert prov["EXEMPLO_Contributos_GIN_Consulta_Espectro_26GHz.docx"] == "Contributo institucional (DGII-GIN)"
    # relatório de autor externo com um comentário de uma autora autorizada
    assert prov["EXEMPLO_Relatorio_Satelites_Autor_Externo.docx"] == "Contributo individual"
    assert prov["EXEMPLO_Nota_reuniao_plano_anual.txt"] in ("Apenas menciona a equipa", "Sem evidência")


def test_comentario_assinado_dgii_gin_nao_e_atribuido_a_pessoa(config, conn, tmp_path):
    root = tmp_path / "R"
    root.mkdir()
    (root / "relatorio_externo.docx").write_bytes(build_docx(
        core={"title": "Relatório de terceiros", "creator": "Ricardo Exemplo"},
        blocks=[("p", ["[EXEMPLO FICTÍCIO] Texto sobre ", ("c", "1", "redes de acesso por satélite"), "."])],
        comments=[{"id": "1", "author": "DGII-GIN", "initials": "PS", "date": "2024-01-01T10:00:00Z",
                   "text": "Sugere-se acrescentar a referência às redes não terrestres."}]))
    _index(config, conn, root)
    res = _engine(config, conn).search(SearchQuery(text="redes não terrestres"))
    c = [r for r in res if r.kind.startswith("comentario")]
    assert c and c[0].author_display == "DGII-GIN (identificação de grupo; autoria individual não identificada)"
    assert c[0].visibility == "institucional" and "Paulo Serra" not in c[0].author_display


def test_tema_nao_configurado_e_pesquisavel(config, conn, tmp_path):
    """A taxonomia nunca restringe a pesquisa: um assunto sem tema configurado é encontrado."""
    root = tmp_path / "R"
    root.mkdir()
    (root / "nota_aquicultura.docx").write_bytes(build_docx(
        core={"title": "Nota", "creator": "Francisco Correia"},
        blocks=[("p", ["[EXEMPLO FICTÍCIO] A monitorização remota da aquicultura offshore por sensores IoT. "
                       + FILLER])]))
    _index(config, conn, root)
    tax = Taxonomy(config.load_taxonomy())
    assert not tax.themes_of("aquicultura offshore")
    eng = _engine(config, conn)
    assert eng.search(SearchQuery(text="aquicultura offshore"))
    assert eng.search_documents(SearchQuery(text="aquicultura"))


def test_contributos_autorizados_em_atas_continuam_visiveis(config, conn, tmp_path):
    root = tmp_path / "R"
    root.mkdir()
    (root / "Ata_da_reuniao_de_coordenacao.docx").write_bytes(build_docx(
        core={"title": "Ata da reunião de coordenação", "creator": "Ricardo Exemplo"},
        blocks=[("p", ["[EXEMPLO FICTÍCIO] Ponto 1: ", ("c", "1", "computação quântica"), ". " + FILLER])],
        comments=[{"id": "1", "author": "Laura Henriques", "initials": "LH", "date": "2024-02-02T10:00:00Z",
                   "text": "Proponho acompanhar a infraestrutura EuroQCI."}]))
    _index(config, conn, root)
    row = conn.execute("SELECT is_institutional, provenance FROM documents").fetchone()
    assert row[0] == 0 and row[1] == "Contributo individual"
    res = _engine(config, conn).search(SearchQuery(text="EuroQCI"))
    assert any(r.author_display == "Laura Henriques" and r.visibility == "autorizado" for r in res)


def test_contributo_coletivo_e_individual(config, conn, tmp_path):
    """Comentários de dois autores autorizados num documento de terceiros: contributo coletivo; de um só:
    contributo individual."""
    root = tmp_path / "R"
    root.mkdir()

    def doc(name, comments):
        (root / name).write_bytes(build_docx(
            core={"title": "Estudo externo", "creator": "Ricardo Exemplo"},
            blocks=[("p", ["[EXEMPLO FICTÍCIO] ", ("c", "1", "A portabilidade"), " e ",
                           ("c", "2", "a numeração"), " são analisadas. " + FILLER])],
            comments=comments))
    c1 = {"id": "1", "author": "Laura Henriques", "initials": "LH", "date": "2024-01-01T10:00:00Z",
          "text": "Propõe-se rever os prazos da portabilidade."}
    c2 = {"id": "2", "author": "Paulo Golar", "initials": "PG", "date": "2024-01-02T10:00:00Z",
          "text": "Acrescentar a capacidade do plano de numeração."}
    doc("coletivo.docx", [c1, c2])
    doc("individual.docx", [c1])
    _index(config, conn, root)
    prov = {r[0]: r[1] for r in conn.execute(
        "SELECT f.name, d.provenance FROM documents d JOIN files f ON f.document_id=d.id")}
    assert prov["coletivo.docx"] == "Contributo coletivo"
    assert prov["individual.docx"] == "Contributo individual"
