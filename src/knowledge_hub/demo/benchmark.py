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
    d["D01"] = ("Inovacao/6G/Contributos_GIM_6G.docx", _docx(
        "Contributos GIM sobre a visão 6G", "Francisco Correia", "2025-04-10T10:00:00Z",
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
        _p("Contributos da CIG para a consulta pública sobre veículos conectados e C-V2X.",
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
        _p("Presentes: GIM, GIN e CIG. Ordem de trabalhos: pontos diversos.")))
    d["D15"] = ("Contributos/Contributos_GIM_metaverso.docx", _docx(
        "Contributos GIM sobre o metaverso", "Carlos Costa", "2024-10-10T10:00:00Z",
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
        header="Ata da reunião do GIM"))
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
                     "notes": "D15 (GIM metaverso) menciona espectro de passagem: conta como resultado irrelevante"},
        "Gigabit Infrastructure Act": {"relevant": [["D20"]], "forbidden": []},
        "redes privadas 5G licenças locais": {"relevant": [["D21"]], "forbidden": []},
    },
    # institucional: deve ser tratado como contributo GIM/GIN/CIG (forte ou provável)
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
        _p("Segue o contributo consolidado da equipa GIM sobre a revisão do quadro de serviço universal. "
           + FILLER * 3, "Conclusões: manter a tarifa social e rever o financiamento. " + FILLER * 2)))
    d["V07"] = ("Externos/satelites_externo.docx", _docx(
        "Satélites", "Ana Exemplo", "2023-03-03T10:00:00Z",
        _p("As constelações de satélites LEO são essenciais. " + FILLER)))
    d["V08"] = ("Reunioes/agenda_gim.docx", _docx(
        "Agenda da reunião GIM", "Paulo Serra", "2024-04-04T10:00:00Z",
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


def generate(dest: str | Path, conjunto: str = "afinacao") -> Path:
    root = Path(dest) / ROOT
    if root.exists():
        shutil.rmtree(root)
    files = {}
    docs = documents() if conjunto == "afinacao" else validation_documents()
    truth_base = GROUND_TRUTH if conjunto == "afinacao" else VALIDATION_TRUTH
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
