"""Biblioteca sintética de AVALIAÇÃO da recuperação documental (dados fictícios).

Cada documento tem um código (D01…). O dicionário GROUND_TRUTH define, manualmente:
- para cada pesquisa, os documentos relevantes que devem ser encontrados na pesquisa normal (respeitando as
  regras de autoria) e os documentos que NÃO podem aparecer;
- para cada documento, a classificação institucional esperada e se é um contributo autónomo.

Utilização: python -m knowledge_hub.demo.benchmark <pasta>   (cria <pasta>/EXEMPLO_Avaliacao e verdade.json)
"""
from __future__ import annotations

import json
import shutil
import sys
from email.message import EmailMessage
from pathlib import Path

from .ooxml_builders import build_docx

MARK = "[EXEMPLO FICTÍCIO – avaliação]"
ROOT = "EXEMPLO_Avaliacao"

P = "Pergunta"
FILLER = ("O presente texto desenvolve a análise técnica e regulatória do tema, com base na experiência acumulada "
          "e nos trabalhos europeus em curso. ")


def _docx(title, author, created, blocks, comments=None, header=None):
    return build_docx(core={"title": title, "creator": author, "created": created, "modified": created},
                      blocks=[("p", [MARK])] + blocks, comments=comments, header=header)


def _p(*texts):
    return [("p", [t]) for t in texts]


def _pdf(path: Path, title: str, author: str, date: str, pages: list[list[str]]):
    import pymupdf
    doc = pymupdf.open()
    for paras in pages:
        page = doc.new_page()
        y = 60
        for t in paras:
            rect = pymupdf.Rect(60, y, 535, y + 300)
            page.insert_textbox(rect, t, fontsize=10)
            y += 22 + 13 * (len(t) // 85 + 1)
    doc.set_metadata({"title": title, "author": author, "creationDate": date, "modDate": date})
    doc.save(str(path))
    doc.close()


def _eml(sender, subject, date, body, mid, irt=None):
    m = EmailMessage()
    m["From"] = sender
    m["To"] = "Equipa <equipa@exemplo.invalid>"
    m["Subject"] = subject
    m["Date"] = date
    m["Message-ID"] = mid
    if irt:
        m["In-Reply-To"] = irt
        m["References"] = irt
    m.set_content(f"{MARK}\n\n{body}\n\nCumprimentos,\n")
    return m.as_bytes()


def documents() -> dict[str, tuple[str, object]]:
    """código -> (caminho relativo, conteúdo em bytes ou função que escreve o ficheiro)."""
    d: dict[str, tuple[str, object]] = {}
    d["D01"] = ("Inovacao/6G/Contributos_GIN_6G.docx", _docx(
        "Contributos GIN sobre a visão 6G", "Francisco Correia", "2025-04-10T10:00:00Z",
        [("h1", "1. Enquadramento")] + _p(
            "A preparação das redes 6G e das IMT-2030 exige identificar desde já as faixas candidatas. " + FILLER * 3,
            "Recomenda-se que a ANACOM acompanhe os estudos do ITU-R sobre IMT-2030. " + FILLER * 2)))
    d["D02"] = ("Arquivo/2024/Documento_final_v3.docx", _docx(
        "Posição GIN sobre o Digital Networks Act", "", "2024-11-20T10:00:00Z",
        [("h1", "Resposta à consulta da Comissão Europeia")] + _p(
            "O Digital Networks Act deve simplificar o quadro regulatório sem reduzir a proteção dos utilizadores. "
            + FILLER * 3,
            "Propõe-se a harmonização dos procedimentos de autorização e da gestão do espectro a nível europeu. "
            + FILLER * 2)))
    d["D03"] = ("Reunioes/notas_reuniao_2024.docx", _docx(
        "Notas", "Laura Henriques", "2024-06-05T10:00:00Z",
        _p("Contributos do DGII-GIN sobre veículos conectados e C-V2X.",
           f"{P} 1: Que faixas devem ser reservadas para C-ITS? Resposta: a faixa dos 5,9 GHz, em neutralidade "
           "tecnológica. " + FILLER * 2,
           f"{P} 2: Como garantir a interoperabilidade? Resposta: através de normas ETSI e testes em ZLT. " + FILLER * 2,
           "Recomendações: acompanhar a mobilidade conectada e automatizada. " + FILLER)))
    d["D04"] = ("Consultas/resposta_questionario.pdf", lambda p: _pdf(
        p, "Resposta ao questionário", "Paulo Golar", "D:20230915100000+00'00'",
        [[MARK, "Response to the BEREC questionnaire on spectrum sharing",
          "To: BEREC Office. Question 1: How can spectrum sharing be promoted? Answer: dynamic spectrum sharing "
          "and licensed shared access should be considered for the 3.8-4.2 GHz band. " + FILLER * 2],
         ["Question 2: Which incentives? Answer: a partilha de espectro entre operadores deve ser voluntária e "
          "baseada em acordos comerciais. " + FILLER * 2,
          "Recommendations: the national regulator should publish guidelines on spectrum sharing. " + FILLER]]))
    d["D05"] = ("Diversos/doc1.docx", _docx(
        "Documento", "João Duque", "2023-02-14T10:00:00Z",
        _p("Note on subsea cables: landing stations require physical protection and route diversity. " + FILLER * 2,
           "The resilience of international connectivity depends on the number of cable landing stations. " + FILLER)))
    d["D06"] = ("Pareceres/Parecer_tecnico_UAS.docx", _docx(
        "Parecer técnico sobre UAS", "Carlos Costa", "2022-09-01T10:00:00Z",
        [("h1", "Parecer")] + _p(
            "Os UAS e o U-space exigem ligações de comando e controlo fiáveis e proteção contra interferências. "
            + FILLER * 3, "Conclusões: propõe-se a coordenação com a ANAC. " + FILLER)))
    d["D07"] = ("Papers/Position_paper_2025.pdf", lambda p: _pdf(
        p, "Position paper", "Mário Florentino", "D:20250301100000+00'00'",
        [[MARK, "Position paper on agentic AI in electronic communications",
          "Autonomous agents and agentic AI raise questions of accountability and supervision. " + FILLER * 3]]))
    d["D08"] = ("Historico/Relatorio_anual_2019.docx", _docx(
        "Relatório anual", "Paulo Serra", "2019-12-15T10:00:00Z",
        [("h1", "1. Introdução")] + _p("Este relatório resume as atividades do ano. " + FILLER * 3) +
        [("h1", "2. Atribuição da faixa dos 700 MHz")] + _p(
            "O processo de leilão foi preparado com regras de reserva para novos entrantes. " + FILLER * 2) +
        [("h1", "3. Obrigações")] + _p(
            "Foram fixadas obrigações de cobertura das zonas rurais e das vias de comunicação. " + FILLER * 2)))
    base9 = [("h1", "Cabos submarinos e estações de amarração")] + _p(
        "Os cabos submarinos são infraestruturas críticas para a conectividade internacional. " + FILLER * 2,
        "Propõe-se um levantamento das rotas e da proteção física dos cabos. " + FILLER)
    d["D09a"] = ("Contributos/Cabos/Contributo_cabos_v1.docx", _docx(
        "Contributo sobre cabos submarinos", "Francisco Correia", "2025-01-10T10:00:00Z", base9))
    d["D09b"] = ("Contributos/Cabos/Contributo_cabos_v2_final.docx", _docx(
        "Contributo sobre cabos submarinos", "Francisco Correia", "2025-02-10T10:00:00Z",
        base9 + _p("Acrescenta-se a referência à cooperação com a NATO e a UE na proteção das estações de amarração.")))
    d["D10"] = ("Consultas/BEREC/comentarios_bor.docx", _docx(
        "Comentários ao relatório BoR (24) 123", "Luís Manica", "2024-07-01T10:00:00Z",
        _p("A ANACOM analisou o documento BoR (24) 123 sobre a evolução do mercado e apresenta observações. "
           + FILLER * 2, "Remete-se também para a resposta ao questionário sobre spectrum sharing de 2023.")))
    d["D11"] = ("Consultas/BEREC/nota_interna_followup.docx", _docx(
        "Seguimento", "Margarida Mendonça", "2024-09-01T10:00:00Z",
        _p("Na sequência do BoR (24) 123, propõe-se acompanhar o tema no próximo plenário. " + FILLER)))
    d["D12"] = ("Externos/partilha_externo.docx", _docx(
        "Nota sobre partilha de espectro", "Ricardo Exemplo", "2024-03-01T10:00:00Z",
        _p("A partilha de espectro e o spectrum sharing devem ser obrigatórios. " + FILLER * 2)))
    d["D13"] = ("Externos/agentes_sem_autor.txt", f"{MARK}\n\nOs agentes de IA e a IA agêntica exigem regras novas.\n")
    d["D14"] = ("Reunioes/presencas.docx", _docx(
        "Lista de presenças", "Paulo Serra", "2024-05-05T10:00:00Z",
        _p("Presentes: GIN e DGII-GIN. Ordem de trabalhos: pontos diversos.")))
    d["D15"] = ("Contributos/Contributos_GIN_metaverso.docx", _docx(
        "Contributos GIN sobre o metaverso", "Carlos Costa", "2024-10-10T10:00:00Z",
        _p("O metaverso e os mundos virtuais exigem redes de baixa latência e espectro adicional para XR. "
           + FILLER * 3)))
    d["D16a"] = ("Correio/datacentres_1.eml", _eml(
        "Margarida Mendonça <mm@exemplo.invalid>", "Data centres e eficiência", "Tue, 04 Mar 2025 10:00:00 +0000",
        "A Comissão prepara regras de energy efficiency para data centres; sugiro acompanharmos.",
        "<dc-1@exemplo.invalid>"))
    d["D16b"] = ("Correio/datacentres_2.eml", _eml(
        "Paulo Golar <pg@exemplo.invalid>", "RE: Data centres e eficiência", "Wed, 05 Mar 2025 10:00:00 +0000",
        "Concordo; os centros de dados devem reportar o consumo energético anual.",
        "<dc-2@exemplo.invalid>", "<dc-1@exemplo.invalid>"))
    d["D17"] = ("Externos/rascunho_sandbox.docx", _docx(
        "Rascunho", "", "2025-05-05T10:00:00Z",
        [("p", ["O projeto prevê ", ("c", "1", "ambientes de testagem da regulamentação"), " para IA."])],
        comments=[{"id": "1", "author": "Margarida Mendonça", "initials": "MM", "date": "2025-05-06T10:00:00Z",
                   "text": "Importa articular a sandbox regulatória com a autoridade de fiscalização do mercado."}]))
    d["D18"] = ("GruposTrabalho/RSPG_6G.docx", _docx(
        "Contributos para o grupo de trabalho RSPG sobre 6G", "Luís Manica", "2025-06-01T10:00:00Z",
        [("h1", "Observações técnicas")] + _p(
            "Para o grupo de trabalho do RSPG sobre 6G, salienta-se a importância da faixa dos 7-8 GHz. " + FILLER * 3,
            "Recomendações: estudar a coexistência com serviços existentes. " + FILLER)))
    d["D19"] = ("Externos/ecc_technical_contribution.docx", _docx(
        "Technical contribution to the ECC working group", "", "2025-03-03T10:00:00Z",
        _p("This technical contribution addresses spectrum sharing studies in the ECC working group. " + FILLER * 3,
           "Proposal: amend section 4 of the draft report. " + FILLER)))
    d["D20"] = ("Arquivo/2023/apresentacao_final.docx", _docx(
        "Documento de trabalho", "", "2023-05-10T10:00:00Z",
        _p("Documento preparado pela equipa GIN no âmbito do questionário da Comissão Europeia sobre o Gigabit "
           "Infrastructure Act.",
           "Questão 1: Que medidas reduzem o custo da implantação de redes? Resposta: o acesso a infraestruturas "
           "físicas existentes e a simplificação do licenciamento municipal. " + FILLER * 2,
           "Questão 2: Que papel para o ponto de informação único? Resposta: deve ser gerido pela autoridade "
           "reguladora. " + FILLER * 2,
           "Recomendações: publicar orientações sobre o acesso às infraestruturas físicas. " + FILLER)))
    d["D21"] = ("GruposTrabalho/comentarios_projeto_relatorio.docx", _docx(
        "Comentários ao projeto de relatório", "Paulo Golar", "2024-02-20T10:00:00Z",
        [("h1", "Observações na generalidade")] + _p(
            "O projeto de relatório do grupo de trabalho sobre redes privadas 5G é equilibrado. " + FILLER * 2) +
        [("h1", "Observações na especialidade")] + _p(
            "Proposta de alteração ao ponto 3.2: substituir «deve» por «pode». " + FILLER,
            "Proposta de redação para a secção 5: acrescentar as licenças locais na faixa dos 3,8-4,2 GHz. "
            + FILLER)))
    d["D22"] = ("Historico/relatorio_atividades_2022.docx", _docx(
        "Relatório de atividades 2022", "Paulo Serra", "2022-12-20T10:00:00Z",
        _p("Durante o ano decorreu a consulta pública sobre o plano estratégico, sem incidentes. " + FILLER * 3,
           "A equipa participou em reuniões internacionais e organizou ações de formação. " + FILLER * 3)))
    d["D23"] = ("Reunioes/ata_reuniao.docx", _docx(
        "Ata da reunião", "Carlos Costa", "2024-03-03T10:00:00Z",
        _p("Ata da reunião de coordenação. " + FILLER * 4,
           "Ponto 2: calendário de férias e organização interna. " + FILLER * 3),
        header="Ata da reunião do GIN"))
    return d


GROUND_TRUTH = {
    "queries": {
        "cabos submarinos": {"relevant": [["D05"], ["D09a", "D09b"]], "forbidden": []},
        "agentes de IA": {"relevant": [["D07"]], "forbidden": ["D13"]},
        "partilha de espectro": {"relevant": [["D04"], ["D10"]], "forbidden": ["D12", "D19"]},
        "drones": {"relevant": [["D06"]], "forbidden": []},
        "Digital Networks Act": {"relevant": [["D02"]], "forbidden": []},
        "6G": {"relevant": [["D01"], ["D18"]], "forbidden": []},
        "veículos conectados": {"relevant": [["D03"]], "forbidden": []},
        "leilão 700 MHz obrigações de cobertura": {"relevant": [["D08"]], "forbidden": []},
        "sandbox regulatória": {"relevant": [["D17"]], "forbidden": []},
        "centros de dados eficiência energética": {"relevant": [["D16a", "D16b"]], "forbidden": []},
        "BoR (24) 123": {"relevant": [["D10"], ["D11"]], "forbidden": []},
        "espectro": {"relevant": [["D04"], ["D08"], ["D02"], ["D18"], ["D06"], ["D21"]], "forbidden": ["D12", "D19"],
                     "notes": "D15 (GIN metaverso) menciona espectro de passagem: conta como resultado irrelevante"},
        "Gigabit Infrastructure Act": {"relevant": [["D20"]], "forbidden": []},
        "redes privadas 5G licenças locais": {"relevant": [["D21"]], "forbidden": []},
    },
    # institucional: deve ser tratado como contributo GIN/DGII-GIN (forte ou provável)
    "institutional": {"D01": True, "D02": True, "D03": True, "D15": True, "D20": True, "D14": False,
                      "D04": False, "D05": False, "D12": False, "D18": False, "D19": False, "D08": False,
                      "D06": False, "D21": False, "D22": False, "D23": False},
    # contributo autónomo (com ou sem sigla): deve ser identificado pelo menos como «possível»
    "autonomous": {"D01": True, "D02": True, "D03": True, "D04": True, "D06": True, "D07": True, "D18": True,
                   "D19": True, "D15": True, "D20": True, "D21": True, "D14": False, "D13": False, "D11": False,
                   "D16a": False, "D22": False, "D23": False, "D08": False},
}


def validation_documents() -> dict[str, tuple[str, object]]:
    """Conjunto de VALIDAÇÃO, escrito depois da afinação do motor e nunca usado para o afinar."""
    d: dict[str, tuple[str, object]] = {}
    d["V01"] = ("Satelite/nota_constelacoes.docx", _docx(
        "Nota", "Laura Henriques", "2021-03-03T10:00:00Z",
        _p("LEO constellations and direct-to-device services may complement terrestrial coverage. " + FILLER * 2)))
    d["V02"] = ("Quantica/memo_pqc.docx", _docx(
        "Memo", "Paulo Golar", "2022-05-05T10:00:00Z",
        _p("A migração para criptografia pós-quântica (PQC) e a QKD exigem planeamento nas redes críticas. " + FILLER)))
    d["V03"] = ("Datacenters/levantamento.docx", _docx(
        "Levantamento", "João Duque", "2023-08-08T10:00:00Z",
        _p("O levantamento identificou 40 datacenters de colocation no território nacional. " + FILLER)))
    d["V04"] = ("ZLT/ensaios_testbed.docx", _docx(
        "Ensaios", "Luís Manica", "2024-01-15T10:00:00Z",
        _p("O testbed instalado na Zona Livre Tecnológica permite ensaios de redes privadas. " + FILLER)))
    d["V05"] = ("Seguranca/nota_nis.docx", _docx(
        "Nota", "Carlos Costa", "2024-10-10T10:00:00Z",
        _p("A transposição da NIS2 implica novas obrigações de notificação de incidentes. " + FILLER)))
    d["V06"] = ("Arquivo/texto_versao_final.docx", _docx(
        "Texto", "", "2020-06-06T10:00:00Z",
        _p("Segue o contributo consolidado da equipa GIN sobre a revisão do quadro de serviço universal. "
           + FILLER * 3, "Conclusões: manter a tarifa social e rever o financiamento. " + FILLER * 2)))
    d["V07"] = ("Externos/satelites_externo.docx", _docx(
        "Satélites", "Ana Exemplo", "2023-03-03T10:00:00Z",
        _p("As constelações de satélites LEO são essenciais. " + FILLER)))
    d["V08"] = ("Reunioes/agenda_gin.docx", _docx(
        "Agenda da reunião GIN", "Paulo Serra", "2024-04-04T10:00:00Z",
        _p("Agenda: 1. Serviço universal. 2. Satélites. 3. Diversos. " + FILLER * 2)))
    return d


VALIDATION_TRUTH = {
    "queries": {
        "satélites": {"relevant": [["V01"]], "forbidden": ["V07"]},
        "computação quântica": {"relevant": [["V02"]], "forbidden": []},
        "centros de dados": {"relevant": [["V03"]], "forbidden": []},
        "Zonas Livres Tecnológicas": {"relevant": [["V04"]], "forbidden": []},
        "cibersegurança": {"relevant": [["V05"]], "forbidden": []},
        "serviço universal": {"relevant": [["V06"]], "forbidden": []},
    },
    "institutional": {"V06": True, "V08": False, "V01": False},
    "autonomous": {"V06": True, "V08": False, "V03": False},
}


def independent_documents() -> dict[str, tuple[str, object]]:
    """Conjunto INDEPENDENTE da auditoria 0.3.0: resultados esperados registados antes de qualquer medição;
    nunca usado para afinar regras, sinónimos ou pesos."""
    d: dict[str, tuple[str, object]] = {}
    d["I01"] = ("Bruxelas/Resposta_DNA_2025.docx", _docx(
        "Resposta", "Francisco Correia", "2025-05-20T10:00:00Z",
        _p("The Digital Networks Act should preserve spectrum harmonisation at EU level. " + FILLER * 2)))
    d["I02"] = ("Pastas/nota_interna_7.docx", _docx(
        "Nota", "", "2024-12-01T10:00:00Z",
        _p("Contributo GIN sobre o Regulamento da IA.",
           "As regulatory sandboxes devem ter critérios de entrada transparentes. " + FILLER * 4),
        header="GIN - Nota interna"))
    d["I03"] = ("Docs/pp_satcom.pdf", lambda p: _pdf(
        p, "Position paper on satellite communications", "Paulo Golar", "D:20240610100000+00'00'",
        [[MARK, "Position paper on satellite communications",
          "Non-terrestrial networks and direct-to-device services, including IRIS², require coordinated "
          "spectrum planning. " + FILLER * 3]]))
    d["I04"] = ("Docs/rascunho_q.docx", _docx(
        "Rascunho", "", "2023-11-11T10:00:00Z",
        [("p", ["O plano nacional prevê ", ("c", "1", "uma rede de distribuição de chaves"), " até 2030."])],
        comments=[{"id": "1", "author": "Laura Henriques", "initials": "LH", "date": "2023-11-12T10:00:00Z",
                   "text": "Convém referir a QKD e a infraestrutura EuroQCI."}]))
    d["I05"] = ("Externos/d2d_externo.docx", _docx(
        "D2D", "Ana Exemplo", "2024-02-02T10:00:00Z",
        _p("Os serviços direct-to-device e os satélites LEO vão transformar o mercado. " + FILLER)))
    d["I06"] = ("Externos/sandbox_anonimo.txt", f"{MARK}\n\nAs sandboxes de IA devem ser abertas a todos.\n")
    d["I07"] = ("Historico/Relatorio_2018.docx", _docx(
        "Relatório 2018", "Carlos Costa", "2018-12-01T10:00:00Z",
        [("h1", "1. Ondas milimétricas")] + _p("A faixa dos 26 GHz foi identificada como prioritária. " + FILLER * 2) +
        [("h1", "2. Participação")] + _p("A equipa respondeu à consulta pública sobre o plano de espectro. "
                                         + FILLER * 2)))
    d["I08a"] = ("Correio/nis_1.eml", _eml(
        "Margarida Mendonça <mm@exemplo.invalid>", "Cibersegurança 5G", "Mon, 03 Feb 2025 10:00:00 +0000",
        "A transposição da NIS2 exige rever a segurança das redes 5G.", "<nis-1@exemplo.invalid>"))
    d["I08b"] = ("Correio/nis_2.eml", _eml(
        "João Duque <jd@exemplo.invalid>", "RE: Cibersegurança 5G", "Tue, 04 Feb 2025 10:00:00 +0000",
        "Concordo; a toolbox 5G da UE também deve ser considerada.", "<nis-2@exemplo.invalid>",
        "<nis-1@exemplo.invalid>"))
    d["I09"] = ("Docs/energy_note.docx", _docx(
        "Energy note", "Luís Manica", "2025-01-15T10:00:00Z",
        _p("Each data center above 500 kW should report its energy consumption. " + FILLER)))
    d["I10"] = ("Docs/mobilidade.docx", _docx(
        "Mobilidade", "Mário Florentino", "2022-04-04T10:00:00Z",
        _p("Os testes de veículos self-driving e de C-ITS exigem corredores dedicados. " + FILLER)))
    d["I11"] = ("Contributos/Contributos_GIN_metaverso_2.docx", _docx(
        "Contributos GIN sobre mundos virtuais", "Paulo Serra", "2023-09-09T10:00:00Z",
        _p("Os mundos virtuais exigem baixa latência; a ligação por satélite é marginal. " + FILLER * 3)))
    d["I12"] = ("Docs/observacoes_projeto.docx", _docx(
        "Observações ao projeto de regulamento", "João Duque", "2021-07-07T10:00:00Z",
        [("h1", "Observações na especialidade")] + _p(
            "Proposta de alteração ao artigo 4.º: as aeronaves não tripuladas devem ser registadas. " + FILLER * 2)))
    return d


INDEPENDENT_TRUTH = {
    "registado_antes_da_medicao": "2026-12-02",
    "queries": {
        "satélites": {"relevant": [["I03"]], "forbidden": ["I05"]},
        "sandboxes de IA": {"relevant": [["I02"]], "forbidden": ["I06"]},
        "computação quântica": {"relevant": [["I04"]], "forbidden": []},
        "26 GHz consulta pública": {"relevant": [["I07"]], "forbidden": []},
        "cibersegurança": {"relevant": [["I08a", "I08b"]], "forbidden": []},
        "centros de dados": {"relevant": [["I09"]], "forbidden": []},
        "veículos autónomos": {"relevant": [["I10"]], "forbidden": []},
        "drones": {"relevant": [["I12"]], "forbidden": []},
        "Digital Networks Act": {"relevant": [["I01"]], "forbidden": []},
    },
    "institutional": {"I02": True, "I11": True, "I01": False, "I07": False, "I12": False, "I05": False},
    "autonomous": {"I02": True, "I11": True, "I03": True, "I12": True, "I07": False, "I08a": False, "I06": False},
}


def nosigla_documents() -> dict[str, tuple[str, object]]:
    """Conjunto «sem sigla» (lote 2 da auditoria 0.3.0): contributos da equipa sem GIN/DGII-GIN e negativos
    difíceis (comunicado, carta de operador, questionário recebido, ata, relatório de terceiros, relatório
    mensal). Resultados esperados registados antes de qualquer alteração ao classificador; nunca usado para o
    afinar."""
    d: dict[str, tuple[str, object]] = {}
    d["L01"] = ("Pareceres/documento.docx", _docx(
        "Documento", "Francisco Correia", "2024-02-12T10:00:00Z",
        _p("Exmos. Senhores, vimos por este meio comentar o projeto de decisão sobre a faixa dos 3,6 GHz. " + FILLER,
           "Na generalidade, o projeto de decisão merece concordância. " + FILLER * 2,
           "Na especialidade, propõe-se a seguinte proposta de alteração ao ponto 4: prever um período de "
           "transição de doze meses. " + FILLER)))
    d["L02"] = ("Bruxelas/resp.docx", _docx(
        "Response", "", "2023-06-01T10:00:00Z",
        _p("Response of the Portuguese NRA to the European Commission consultation on the review of the "
           "roaming regulation. " + FILLER,
           "The Portuguese NRA considers that wholesale roaming caps should be reviewed every two years. "
           + FILLER * 3)))
    d["L03"] = ("BEREC/comentarios_wg.docx", _docx(
        "Comentários", "João Duque", "2024-09-09T10:00:00Z",
        _p("Para: BEREC. Assunto: projeto de relatório sobre a resiliência das redes. " + FILLER,
           "A ANACOM considera que o relatório deve incluir os cabos submarinos e as estações de amarração. "
           + FILLER * 2, "Recomendações: acrescentar um capítulo sobre a cooperação transfronteiriça. " + FILLER)))
    d["L04"] = ("Questionarios/respostas.docx", _docx(
        "Respostas", "Laura Henriques", "2022-03-03T10:00:00Z",
        _p("Pergunta 1: Que medidas foram adotadas para a migração pós-quântica? Resposta: a ANACOM entende que "
           "o inventário criptográfico é o primeiro passo. " + FILLER,
           "Pergunta 2: Existem projetos de QKD? Resposta: sim, no âmbito da infraestrutura EuroQCI. " + FILLER)))
    d["L05"] = ("Notas/nota_regulamento.docx", _docx(
        "Nota sobre a proposta de regulamento", "Carlos Costa", "2021-11-11T10:00:00Z",
        _p("A proposta de regulamento sobre identificação eletrónica levanta questões de interoperabilidade. "
           + FILLER * 2, "Propostas de redação: no artigo 6.º, substituir «assegurar» por «promover». " + FILLER,
           "Conclusões: a proposta pode ser apoiada com as alterações indicadas. " + FILLER)))
    d["L06"] = ("Posicoes/roaming.docx", _docx(
        "Posição da ANACOM sobre o roaming regulado", "Paulo Golar", "2020-05-05T10:00:00Z",
        _p("Posição da ANACOM sobre o roaming regulado nas fronteiras terrestres. " + FILLER * 2,
           "Recomendações: manter a obrigação de transparência dos tarifários. " + FILLER)))
    d["L07"] = ("Comunicados/comunicado_leilao.docx", _docx(
        "Comunicado", "", "2021-10-29T10:00:00Z",
        _p("A ANACOM considera que o leilão decorreu com normalidade e agradece a participação dos operadores. "
           + FILLER * 3)))
    d["L08"] = ("Recebidos/carta_operador.docx", _docx(
        "Carta", "Ricardo Exemplo", "2024-03-01T10:00:00Z",
        _p("Exmos. Senhores, a nossa empresa vem apresentar observações ao projeto de decisão. " + FILLER,
           "Na generalidade, discordamos do projeto. Proposta de alteração: eliminar o ponto 3. " + FILLER * 2)))
    d["L09"] = ("Recebidos/questionario.docx", _docx(
        "Questionário", "Ana Exemplo", "2023-01-20T10:00:00Z",
        _p("Questionário sobre redes privadas. Pergunta 1: Que faixas utiliza? Pergunta 2: Quantos utilizadores "
           "tem? Pergunta 3: Que serviços oferece? " + FILLER)))
    d["L10"] = ("Reunioes/ata_coordenacao.docx", _docx(
        "Ata da reunião de coordenação", "Paulo Serra", "2024-06-06T10:00:00Z",
        _p("Recomendações: rever o calendário de trabalho. Proposta de alteração da ordem dos pontos. " + FILLER * 2)))
    d["L11"] = ("Externos/estudo_consultora.docx", _docx(
        "Estudo de mercado", "", "2023-04-04T10:00:00Z",
        _p("The study analyses the market for satellite backhaul. The position of ANACOM on this topic is not "
           "yet known. " + FILLER * 2, "Conclusions: demand will grow by 10 % per year. " + FILLER)))
    d["L12"] = ("Interno/relatorio_mensal.docx", _docx(
        "Relatório mensal de atividades", "Mário Florentino", "2024-07-31T10:00:00Z",
        _p("Durante o mês foram acompanhados vários processos europeus. " + FILLER * 3,
           "Conclusões: o plano de atividades está a ser cumprido. " + FILLER)))
    return d


NOSIGLA_TRUTH = {
    "registado_antes_da_medicao": "2026-12-02",
    "queries": {
        "projeto de decisão 3,6 GHz": {"relevant": [["L01"]], "forbidden": ["L08"]},
        "roaming": {"relevant": [["L02"], ["L06"]], "forbidden": []},
        "criptografia pós-quântica": {"relevant": [["L04"]], "forbidden": []},
    },
    # sem sigla: nenhum documento é contributo institucional GIN/DGII-GIN
    "institutional": {c: False for c in ("L01", "L02", "L03", "L04", "L05", "L06", "L07", "L08", "L09", "L10",
                                         "L11", "L12")},
    # contributo autónomo da equipa: deve ser identificado pelo menos como «possível»
    "autonomous": {"L01": True, "L02": True, "L03": True, "L04": True, "L05": True, "L06": True,
                   "L07": False, "L08": False, "L09": False, "L10": False, "L11": False, "L12": False},
}


def final_documents() -> dict[str, tuple[str, object]]:
    """Conjunto de VALIDAÇÃO FINAL da versão 0.4.0, registado antes de qualquer medição e nunca usado para
    afinar: temas não configurados na taxonomia, contributos curtos e longos, contributos dentro de documentos
    de terceiros (comentário e alteração registada), correio eletrónico e temas históricos."""
    d: dict[str, tuple[str, object]] = {}
    d["F01"] = ("Numeracao/portabilidade_2016.docx", _docx(
        "Nota", "Francisco Correia", "2016-04-04T10:00:00Z",
        _p("A portabilidade de números deve concluir-se num dia útil, sem interrupção do serviço. " + FILLER * 3,
           "Propõe-se rever as compensações por atraso na portabilidade. " + FILLER * 2)))
    d["F02"] = ("Recebidos/estudo_numeracao.docx", _docx(
        "Estudo sobre numeração", "Ana Exemplo", "2017-05-05T10:00:00Z",
        [("p", ["O plano de numeração tem capacidade suficiente. ", ("c", "1", "Os prazos atuais"),
                " são adequados. " + FILLER])],
        comments=[{"id": "1", "author": "João Duque", "initials": "JD", "date": "2017-05-06T10:00:00Z",
                   "text": "Discordo: a portabilidade dos números móveis continua a demorar demasiado."}]))
    d["F03"] = ("Recebidos/posicao_operador_portabilidade.docx", _docx(
        "Posição sobre portabilidade", "Ricardo Exemplo", "2017-06-06T10:00:00Z",
        _p("A portabilidade de números impõe custos excessivos aos operadores. " + FILLER * 2)))
    d["F04"] = ("Postal/nota_curta.docx", _docx(
        "Nota", "Laura Henriques", "2012-03-03T10:00:00Z",
        _p("O serviço postal universal deve manter a densidade de estabelecimentos postais nas zonas rurais.")))
    d["F05"] = ("Postal/relatorio_postal_2014.docx", _docx(
        "Relatório", "Paulo Golar", "2014-11-11T10:00:00Z",
        [("h1", "1. Enquadramento")] + _p(FILLER * 4) + [("h1", "2. Prestador do serviço universal")] + _p(
            "A qualidade do serviço postal universal é avaliada por indicadores de demora de encaminhamento. "
            + FILLER * 3) + [("h1", "3. Outros temas")] + _p(FILLER * 4)))
    d["F06"] = ("Acessibilidade/nota_112.docx", _docx(
        "Nota", "Mário Florentino", "2019-09-09T10:00:00Z",
        _p("A acessibilidade do número de emergência 112 para pessoas surdas exige serviços de texto em tempo "
           "real. " + FILLER * 2)))
    d["F07"] = ("Correio/radioastronomia.eml", _eml(
        "Margarida Mendonça <mm@exemplo.invalid>", "Radioastronomia", "Wed, 10 Jul 2024 10:00:00 +0000",
        "As estações de radioastronomia precisam de zonas de proteção contra emissões nas faixas vizinhas.",
        "<radio-1@exemplo.invalid>"))
    d["F08"] = ("Historico/tdt_2009.docx", _docx(
        "Televisão digital", "Paulo Serra", "2009-02-02T10:00:00Z",
        _p("A televisão digital terrestre (TDT) substituirá a difusão analógica; o switch-off deve ser "
           "acompanhado de apoio à população. " + FILLER * 3)))
    d["F09"] = ("Diversos/faturacao.docx", _docx(
        "Faturação", "Luís Manica", "2018-08-08T10:00:00Z",
        _p("A faturação detalhada deve identificar todos os serviços de valor acrescentado. " + FILLER * 2)))
    d["F10"] = ("Externos/radioastronomia_anonimo.txt",
                f"{MARK}\n\nA radioastronomia deve ter prioridade absoluta sobre as redes móveis.\n")
    d["F11"] = ("Arquivo/doc_final.docx", _docx(
        "Contributos GIN sobre constelações de satélites", "", "2025-03-03T10:00:00Z",
        _p("As constelações de satélites em órbita baixa exigem coordenação de espectro na UIT. " + FILLER * 3,
           "Recomendações: acompanhar o programa IRIS². " + FILLER * 2)))
    d["F12"] = ("Recebidos/guia_acessibilidade.docx", _docx(
        "Guia", "Ana Exemplo", "2021-01-21T10:00:00Z",
        [("p", ["Os serviços devem ser utilizáveis por todos. " + FILLER,
                ("ins", "Paulo Golar", "2021-01-22T10:00:00Z",
                 " Acrescenta-se a acessibilidade dos tarifários para pessoas com deficiência visual.")])]))
    return d


FINAL_TRUTH = {
    "registado_antes_da_medicao": "2026-12-03",
    "queries": {
        "portabilidade de números": {"relevant": [["F01"], ["F02"]], "forbidden": ["F03"]},
        "serviço postal universal": {"relevant": [["F04"], ["F05"]], "forbidden": []},
        "acessibilidade": {"relevant": [["F06"], ["F12"]], "forbidden": []},
        "radioastronomia": {"relevant": [["F07"]], "forbidden": ["F10"]},
        "televisão digital terrestre": {"relevant": [["F08"]], "forbidden": []},
        "constelações de satélites": {"relevant": [["F11"]], "forbidden": []},
    },
    "institutional": {"F11": True, "F01": False, "F02": False, "F04": False, "F05": False, "F09": False},
    "autonomous": {"F11": True, "F09": False, "F02": False, "F12": False},
}


def generate(dest: str | Path, conjunto: str = "afinacao") -> Path:
    root = Path(dest) / ROOT
    if root.exists():
        shutil.rmtree(root)
    files = {}
    docs = {"afinacao": documents, "validacao": validation_documents,
            "independente": independent_documents, "sem_sigla": nosigla_documents,
            "final": final_documents}[conjunto]()
    truth_base = {"afinacao": GROUND_TRUTH, "validacao": VALIDATION_TRUTH,
                  "independente": INDEPENDENT_TRUTH, "sem_sigla": NOSIGLA_TRUTH, "final": FINAL_TRUTH}[conjunto]
    for code, (rel, content) in docs.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if callable(content):
            content(p)
        elif isinstance(content, str):
            p.write_text(content, encoding="utf-8")
        else:
            p.write_bytes(content)
        files[code] = rel
    truth = dict(truth_base, files=files, conjunto=conjunto)
    (Path(dest) / "verdade.json").write_text(json.dumps(truth, ensure_ascii=False, indent=2), "utf-8")
    return root


if __name__ == "__main__":
    print(generate(sys.argv[1] if len(sys.argv) > 1 else ".", sys.argv[2] if len(sys.argv) > 2 else "afinacao"))
