import pytest

from knowledge_hub.core.classify import Classifier

LONG = "Texto de desenvolvimento sobre espectro e redes. " * 80


@pytest.mark.parametrize("filename,label", [
    ("Contributos GIN - 5G.docx", "GIN"),
    ("Contributo_GIN_Satelites.docx", "GIN"),
    ("Contributos_GIN.pdf", "GIN"),
    ("contributo-gin.docx", "GIN"),
    ("GIN Contributions on AI.pptx", "GIN"),
    ("GIN_Contribution_v2.docx", "GIN"),
    ("2026_DGII-GIN_contributo.docx", "DGII-GIN"),
    ("DGII_GIN parecer.docx", "DGII-GIN"),
])
def test_variantes_no_nome_do_ficheiro(filename, label):
    c = Classifier().classify(filename=filename, full_text=LONG, word_count=800)
    assert label in c.labels
    assert c.is_institutional


def test_identificacao_por_titulo_e_cabecalho_sem_nome_de_ficheiro():
    c = Classifier().classify(filename="documento_final.docx", header_text="DGII-GIN | Documento de trabalho",
                              title="Parecer sobre 6G", full_text=LONG, word_count=800)
    assert c.is_institutional and "DGII-GIN" in c.labels
    assert c.doc_kind == "parecer"


@pytest.mark.parametrize("filename", ["Contributos GIM.docx", "Contributo CIG drones.docx",
                                      "GIM Contributions on AI.pptx", "Parecer_CIG.docx"])
def test_gim_e_cig_nao_sao_designacoes_reconhecidas(filename):
    """GIM e CIG nunca foram designações da equipa (correção 0.4.0): não geram rótulo nem classificação."""
    c = Classifier().classify(filename=filename, full_text=LONG, word_count=800)
    assert not ({"GIM", "CIG"} & set(c.labels))
    assert not c.is_institutional


def test_padroes_por_defeito_so_tem_gin_e_dgii_gin():
    from knowledge_hub.config import Config
    import tempfile
    data = Config(tempfile.mkdtemp()).load_patterns()
    assert sorted(g["rotulo"] for g in data["grupos"]) == ["DGII-GIN", "GIN"]
    assert "gim" not in str(data).lower() and "cig" not in str(data).lower()
    # as consultas públicas não são tipo, categoria nem critério privilegiado (podem surgir como mais um
    # destinatário possível de uma resposta, ao lado de questionários, inquéritos e pedidos)
    nomes = [t["tipo"] + " " + t["designacao"] for t in data["tipos_documentais"]]
    assert not any("consulta" in n.lower() for n in nomes)


def test_dgii_gin_nao_duplica_gin():
    c = Classifier().classify(filename="x.docx", header_text="DGII-GIN", title="Contributos", word_count=500)
    assert "DGII-GIN" in c.labels and "GIN" not in c.labels


def test_mencao_ao_grupo_sem_contexto_de_contributo():
    c = Classifier().classify(filename="Nota reuniao.txt", full_text="O GIN apresentou o plano anual.", word_count=6)
    assert not c.is_institutional and c.confidence in ("não confirmada", "possível")


def test_dgii_gin_com_contributo():
    c = Classifier().classify(filename="Contributo DGII-GIN drones.docx", full_text=LONG, word_count=800)
    assert c.is_institutional and "DGII-GIN" in c.labels


def test_acronimo_em_minusculas_no_corpo_nao_conta():
    c = Classifier().classify(filename="nota.docx", full_text="um gin tónico e o gim são bebidas " * 50, word_count=400)
    assert c.labels == []


def test_documento_de_contributo_sem_grupo_e_candidato():
    c = Classifier().classify(filename="Observacoes BEREC.docx",
                              title="Observações da ANACOM ao relatório", full_text=LONG, word_count=800)
    assert not c.is_institutional and c.doc_kind == "observacoes" and c.confidence == "possível"


@pytest.mark.parametrize("title,kind", [
    ("Position paper on 6G spectrum", "position_paper"),
    ("Documento de posição sobre cabos submarinos", "position_paper"),
    ("Parecer GIN sobre drones", "parecer"),
    ("Technical contribution to RSPG", "contributo_tecnico"),
])
def test_tipos_documentais(title, kind):
    c = Classifier().classify(filename="x.docx", title=title, word_count=100)
    assert c.doc_kind == kind


def test_email_nao_e_documento_autonomo():
    c = Classifier().classify(filename="msg.eml", title="Contributos GIN – cabos", full_text=LONG, word_count=800,
                              family="email")
    assert "GIN" in c.labels and not c.is_institutional


def test_evidencia_registada():
    c = Classifier().classify(filename="Contributos_GIN.docx", title="Contributos GIN", word_count=900)
    zonas = {e["zona"] for e in c.evidence}
    assert "nome do ficheiro" in zonas and "título" in zonas


def test_termos_adicionais_configuraveis():
    c = Classifier(extra_terms=[{"term": "nota de enquadramento", "doc_kind": "contributo_tecnico"}]).classify(
        filename="GIN nota de enquadramento.docx", word_count=50)
    assert c.doc_kind == "contributo_tecnico" and c.is_institutional


def test_sigla_isolada_nao_classifica():
    # sigla no nome de um documento extenso, sem qualquer contexto de contributo
    c = Classifier().classify(filename="GIN 2025.docx", full_text=LONG, word_count=800)
    assert "GIN" in c.labels and not c.is_institutional and c.confidence == "possível"
    c = Classifier().classify(filename="ata.docx", full_text="Presentes: GIN e DGII-GIN.", word_count=5)
    assert not c.is_institutional and c.confidence == "não confirmada"


@pytest.mark.parametrize("kw,level", [
    ({"filename": "Contributos GIN.docx"}, "forte"),
    ({"filename": "GIN.docx", "full_text": "Segue o contributo da equipa. " * 30, "word_count": 150}, "provável"),
    ({"filename": "x.docx", "title": "Parecer", "full_text": "Posição GIN. " * 5,
      "word_count": 30}, "provável"),
    ({"filename": "Contributos GIN.eml", "family": "email"}, "possível"),
])
def test_quatro_niveis_de_confianca(kw, level):
    assert Classifier().classify(**kw).confidence == level


def test_padroes_editaveis_no_ficheiro_yaml(tmp_path):
    from knowledge_hub.config import Config
    cfg = Config(tmp_path)
    data = cfg.load_patterns()
    data["grupos"].append({"rotulo": "GTX", "institucional": True, "ambiguo": False, "expressoes": ["GTX"]})
    cfg.save_patterns(data)
    cfg.add_classification_phrase("nota de enquadramento", "contributo_tecnico")
    c = Classifier(cfg.load_patterns()).classify(filename="GTX nota de enquadramento.docx")
    assert c.labels == ["GTX"] and c.confidence == "forte" and c.doc_kind == "contributo_tecnico"
    assert cfg.patterns_path.read_text("utf-8").startswith("# Padrões")  # comentários preservados
