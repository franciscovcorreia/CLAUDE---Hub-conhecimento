"""Lote 2: relações entre documentos. Um nome igual, sozinho, nunca torna dois documentos versões."""
from knowledge_hub.demo.benchmark import FILLER
from knowledge_hub.demo.ooxml_builders import build_docx
from knowledge_hub.indexing.library import Library
from knowledge_hub.indexing.service import IndexService
from knowledge_hub.services.relations import RelationFinder

AUTOR = {"creator": "Francisco Correia"}
AVISO = "[EXEMPLO FICTÍCIO] Este documento é de uso interno e não deve ser divulgado fora da equipa de trabalho."
A = ["Os cabos submarinos são infraestruturas críticas para a conectividade internacional de Portugal.",
     "Propõe-se um levantamento das rotas, das estações de amarração e da proteção física dos cabos.",
     "A cooperação europeia na reparação de cabos deve ser reforçada com meios navais dedicados."]
B = ["A computação quântica exige planear desde já a migração para criptografia pós-quântica nas redes.",
     "A infraestrutura EuroQCI prevê ligações de distribuição quântica de chaves entre Estados-Membros.",
     "Os operadores devem inventariar os sistemas criptográficos vulneráveis até ao final do ano."]


def _docx(path, title, paras):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(build_docx(core={"title": title, **AUTOR}, blocks=[("p", [AVISO])] + [("p", [p]) for p in paras]))


def _rels(config, conn, root):
    Library(conn).add_folder(str(root))
    IndexService(config).run()
    ids = {r[0]: r[1] for r in conn.execute("SELECT f.path, f.document_id FROM files f")}
    by_name = {p.replace("\\", "/").split("/R/", 1)[1]: d for p, d in ids.items()}
    return RelationFinder(conn), by_name


def test_tipos_de_relacao(config, conn, tmp_path):
    root = tmp_path / "R"
    _docx(root / "a/Contributo.docx", "Contributo sobre cabos", A)
    _docx(root / "b/Contributo.docx", "Contributo sobre quântica", B)                     # mesmo nome, outro tema
    _docx(root / "c/Contributo_v2.docx", "Contributo sobre cabos", A + ["Acrescenta-se a referência à NATO."])
    _docx(root / "d/nota_x.docx", "Nota", A[:2] + ["Parágrafo novo sobre outra matéria regulatória."])
    (root / "e").mkdir()
    (root / "e/copia.txt").write_text("\n\n".join([AVISO] + A), "utf-8")                 # mesmo texto, outro formato
    for i in range(6):  # o aviso repete-se em muitos documentos: não deve criar relações
        _docx(root / f"outros/doc_{i}.docx", f"Tema {i}", [AVISO, f"Texto independente número {i}. " + FILLER])
    rf, d = _rels(config, conn, root)
    rel = {r.document_id: r for r in rf.related(d["a/Contributo.docx"], include_hidden=True, limit=50)}
    assert rel[d["b/Contributo.docx"]].type == "nomes_iguais"
    assert "não são versões" in " ".join(rel[d["b/Contributo.docx"]].reasons)
    assert rel[d["c/Contributo_v2.docx"]].type == "versao"
    assert rel[d["d/nota_x.docx"]].type == "possivel_versao"
    assert rel[d["e/copia.txt"]].type == "duplicado_exato"
    assert all(d[f"outros/doc_{i}.docx"] not in rel or rel[d[f"outros/doc_{i}.docx"]].type == "terminologia"
               for i in range(6))


def test_titulo_comum_nao_e_citacao(config, conn, tmp_path):
    """Um ficheiro de texto cujo «título» é um cabeçalho comum a muitos documentos não é citado por todos."""
    root = tmp_path / "R"
    root.mkdir()
    cab = "Cabeçalho interno da equipa de trabalho"
    (root / "anonimo.txt").write_text(cab + "\n\nA radioastronomia precisa de zonas de proteção.", "utf-8")
    for i in range(7):
        _docx(root / f"d/doc_{i}.docx", f"Documento {i}", [cab, f"Texto independente número {i}. " + FILLER])
    _docx(root / "cita/nota.docx", "Nota", ["Ver o documento «" + cab + "» e as zonas de proteção."])
    rf, by = _rels(config, conn, root)
    tipos = [r.type for r in rf.related(by["anonimo.txt"])]
    assert tipos.count("referencia") == 0
