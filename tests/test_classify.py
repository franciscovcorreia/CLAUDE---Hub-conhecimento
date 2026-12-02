import pytest

from knowledge_hub.core.classify import Classifier

LONG = "Texto de desenvolvimento sobre espectro e redes. " * 80


@pytest.mark.parametrize("filename,label", [
    ("Contributos GIM - 5G.docx", "GIM"),
    ("Contributo_GIM_Satelites.docx", "GIM"),
    ("Contributos_GIN.pdf", "GIN"),
    ("contributo-gin consulta.docx", "GIN"),
    ("GIM Contributions on AI.pptx", "GIM"),
    ("GIM_Contribution_v2.docx", "GIM"),
    ("2026_DGII-GIN_resposta_consulta.docx", "DGII-GIN"),
])
def test_variantes_no_nome_do_ficheiro(filename, label):
    c = Classifier().classify(filename=filename, full_text=LONG, word_count=800)
    assert label in c.labels
    assert c.is_institutional


def test_identificacao_por_titulo_e_cabecalho_sem_nome_de_ficheiro():
    c = Classifier().classify(filename="documento_final.docx", header_text="DGII-GIN | Documento de trabalho",
                              title="Resposta à consulta pública sobre 6G", full_text=LONG, word_count=800)
    assert c.is_institutional and "DGII-GIN" in c.labels
    assert c.doc_kind == "resposta_consulta"


def test_gim_gin_cig_classificados_separadamente():
    c = Classifier().classify(filename="Contributos GIM e GIN.docx", full_text=LONG, word_count=800)
    assert c.labels == ["GIM", "GIN"]


def test_dgii_gin_nao_duplica_gin():
    c = Classifier().classify(filename="x.docx", header_text="DGII-GIN", title="Contributos", word_count=500)
    assert "DGII-GIN" in c.labels and "GIN" not in c.labels


def test_cig_ambiguo_sem_contexto_de_contributo():
    c = Classifier().classify(filename="Nota reuniao CIG.txt", full_text="A CIG apresentou o plano anual.", word_count=6)
    assert "CIG" in c.labels and not c.is_institutional and c.confidence == "não confirmada"


def test_cig_com_contributo_e_consulta():
    c = Classifier().classify(filename="Contributo CIG consulta publica drones.docx", full_text=LONG, word_count=800)
    assert c.is_institutional and "CIG" in c.labels


def test_acronimo_em_minusculas_no_corpo_nao_conta():
    c = Classifier().classify(filename="nota.docx", full_text="um gin tónico e o gim são bebidas " * 50, word_count=400)
    assert c.labels == []


def test_documento_de_contributo_sem_grupo_e_candidato():
    c = Classifier().classify(filename="Resposta a consulta publica BEREC.docx",
                              title="Resposta da ANACOM à consulta pública", full_text=LONG, word_count=800)
    assert not c.is_institutional and c.doc_kind == "resposta_consulta" and c.confidence == "possível"


@pytest.mark.parametrize("title,kind", [
    ("Position paper on 6G spectrum", "position_paper"),
    ("Documento de posição sobre cabos submarinos", "position_paper"),
    ("Parecer GIM sobre drones", "parecer"),
    ("Comentários consolidados ao projeto", "comentarios_consolidados"),
    ("Technical contribution to RSPG", "contributo_tecnico"),
    ("Consultation response – Digital Networks Act", "resposta_consulta"),
])
def test_tipos_documentais(title, kind):
    c = Classifier().classify(filename="x.docx", title=title, word_count=100)
    assert c.doc_kind == kind


def test_email_nao_e_documento_autonomo():
    c = Classifier().classify(filename="msg.eml", title="Contributos GIN – cabos", full_text=LONG, word_count=800,
                              family="email")
    assert "GIN" in c.labels and not c.is_institutional


def test_evidencia_registada():
    c = Classifier().classify(filename="Contributos_GIM.docx", title="Contributos GIM", word_count=900)
    zonas = {e["zona"] for e in c.evidence}
    assert "nome do ficheiro" in zonas and "título" in zonas


def test_termos_adicionais_configuraveis():
    c = Classifier(extra_terms=[{"term": "nota de enquadramento", "doc_kind": "contributo_tecnico"}]).classify(
        filename="GIN nota de enquadramento.docx", word_count=50)
    assert c.doc_kind == "contributo_tecnico" and c.is_institutional


def test_sigla_isolada_nao_classifica():
    # sigla no nome de um documento extenso, sem qualquer contexto de contributo
    c = Classifier().classify(filename="GIM 2025.docx", full_text=LONG, word_count=800)
    assert "GIM" in c.labels and not c.is_institutional and c.confidence == "possível"
    c = Classifier().classify(filename="ata.docx", full_text="Presentes: GIM e CIG.", word_count=5)
    assert not c.is_institutional and c.confidence == "não confirmada"


@pytest.mark.parametrize("kw,level", [
    ({"filename": "Contributos GIM.docx"}, "forte"),
    ({"filename": "GIM.docx", "full_text": "Segue o contributo da equipa. " * 30, "word_count": 150}, "provável"),
    ({"filename": "x.docx", "title": "Resposta à consulta pública", "full_text": "Posição GIN. " * 5,
      "word_count": 30}, "provável"),
    ({"filename": "Contributo CIG consulta.docx"}, "provável"),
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
