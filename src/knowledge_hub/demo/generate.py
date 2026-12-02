"""Gerador da biblioteca de demonstração com dados FICTÍCIOS.

Todos os ficheiros têm o prefixo EXEMPLO_ e o texto «[EXEMPLO FICTÍCIO]».
Os conteúdos são inventados para teste e não representam posições da ANACOM.
Os nomes dos autores autorizados são usados apenas como metadados fictícios
para demonstrar a identificação de autoria.

Utilização:  python -m knowledge_hub.demo.generate <pasta_destino>
"""
from __future__ import annotations

import io
import os
import shutil
import sys
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

from .cfb_writer import build_msg
from .ooxml_builders import add_parts, build_docx

MARK = "[EXEMPLO FICTÍCIO – dados de demonstração]"
ROOT_NAME = "EXEMPLO_Biblioteca"

LOREM_5G = ("A evolução das redes 5G exige uma gestão eficiente do espectro radioelétrico, em particular "
            "na faixa dos 26 GHz e na faixa dos 3,6 GHz. A harmonização europeia, coordenada no âmbito da "
            "CEPT e do RSPG, condiciona as condições técnicas de utilização. Importa assegurar condições "
            "de concorrência, previsibilidade regulatória e incentivos ao investimento em infraestruturas "
            "digitais e redes de capacidade muito elevada. ")


def _w(path: Path, data: bytes | str):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_bytes(data)
    return path


def docx_gin_26ghz() -> bytes:
    long = LOREM_5G * 4
    return build_docx(
        core={"title": "Contributos GIN – Consulta pública sobre a faixa dos 26 GHz", "creator": "Francisco Correia",
              "lastModifiedBy": "Paulo Serra", "created": "2026-02-10T09:00:00Z", "modified": "2026-03-02T17:30:00Z",
              "subject": "Resposta à consulta pública"},
        company="EXEMPLO",
        header=f"DGII-GIN · Contributos GIN · {MARK}",
        footnotes=["Ver Decisão ECC (22)06 e Regulamento (UE) 2018/1972 (referências fictícias para teste)."],
        blocks=[
            ("title", "Contributos GIN – Consulta pública sobre a faixa dos 26 GHz"),
            ("p", [MARK]),
            ("h1", "1. Enquadramento"),
            ("p", [long, ("fn", 1)]),
            ("p", [("pb",), "A presente resposta à consulta pública reúne os contributos técnicos da equipa sobre 5G e espectro."]),
            ("h1", "3. Comentários da equipa"),
            ("h2", "3.2 Direitos de utilização"),
            ("p", ["A atribuição de ", ("c", "1", "direitos de utilização de frequências"),
                   " deve prever obrigações de cobertura proporcionais",
                   ("ins", "Paulo Serra", "2026-02-20T10:15:00Z", " e mecanismos de partilha de espectro"),
                   ("del", "PS", "2026-02-20T10:16:00Z", " sem qualquer exceção"), "."]),
            ("p", ["As licenças locais podem favorecer redes privadas 5G em ambiente industrial ",
                   ("c", "3", "e em Zonas Livres Tecnológicas"), "."]),
            ("p", ["O texto seguinte foi comentado por pessoas fora da lista ", ("c", "4", "sobre leilões de espectro"), "."]),
            ("table", [["Faixa", "Utilização prevista"], ["26 GHz", "Ondas milimétricas para 5G e acesso fixo sem fios"],
                       ["3,6 GHz", "Cobertura nacional 5G"]]),
            ("p", [("pb",), "Conclui-se que a abordagem proposta é adequada, com as reservas indicadas nos comentários."]),
        ],
        comments=[
            {"id": "1", "author": "João Duque", "initials": "JD", "date": "2026-02-18T11:00:00Z",
             "date_utc": "2026-02-18T11:00:00Z",
             "text": "Sugiro clarificar a duração dos direitos de utilização de frequências e as condições de renovação."},
            {"id": "2", "author": "Francisco Correia", "initials": "FC", "date": "2026-02-19T09:30:00Z",
             "text": "Concordo. Acrescentei referência ao prazo de 15 anos previsto no projeto de decisão.", "parent": "1"},
            {"id": "3", "author": "Utilizador", "initials": "U", "date": "2026-02-21T08:00:00Z",
             "text": "Comentário sem autoria identificável sobre ZLT."},
            {"id": "4", "author": "Ricardo Exemplo", "initials": "RE", "date": "2026-02-22T08:00:00Z",
             "text": "Comentário de um autor não autorizado sobre leilões de espectro."},
        ])


def docx_cig_drones() -> bytes:
    body = ("A utilização de drones e o desenvolvimento do U-space exigem coordenação entre autoridades. "
            "As comunicações de comando e controlo de aeronaves não tripuladas devem usar faixas de frequências "
            "adequadas, com proteção contra interferências. ") * 12
    return build_docx(
        core={"title": "Contributo CIG – Consulta pública sobre drones e U-space", "creator": "",
              "created": "2025-11-05T10:00:00Z", "modified": "2025-11-06T10:00:00Z"},
        blocks=[("title", "Contributo CIG – Consulta pública sobre drones e U-space"), ("p", [MARK]),
                ("h1", "Observações gerais"), ("p", [body]),
                ("p", ["Recomenda-se ", ("c", "1", "a criação de um regime de testes"), " em ambiente controlado."])],
        comments=[{"id": "1", "author": "Utilizador", "initials": "U", "date": "2025-11-05T12:00:00Z",
                   "text": "Rever esta recomendação (autoria não identificada)."}])


def docx_satelites_externo() -> bytes:
    return build_docx(
        core={"title": "Relatório sobre constelações de satélites em órbita baixa", "creator": "Ana Exemplo",
              "created": "2025-09-01T10:00:00Z", "modified": "2025-09-02T10:00:00Z"},
        blocks=[("title", "Relatório sobre constelações de satélites"), ("p", [MARK]),
                ("p", ["As constelações em órbita baixa (LEO) e os serviços direct-to-device alteram o mercado das "
                       "comunicações por satélite. ", ("c", "1", "A coordenação de espectro na UIT é determinante"), "."])],
        comments=[{"id": "1", "author": "Laura Henriques", "initials": "LH", "date": "2025-09-03T15:00:00Z",
                   "text": "Importa referir também o programa IRIS² e o impacto nas redes não terrestres (NTN)."}])


def docx_anexo_cabos() -> bytes:
    return build_docx(
        core={"title": "Nota técnica sobre cabos submarinos", "creator": "Francisco Correia",
              "created": "2026-01-12T10:00:00Z", "modified": "2026-01-12T10:00:00Z"},
        blocks=[("title", "Nota técnica sobre cabos submarinos"), ("p", [MARK]),
                ("p", ["Os cabos submarinos e as estações de amarração são infraestruturas críticas para a "
                       "conectividade internacional de Portugal. Propõe-se um levantamento da resiliência das rotas."])])


def docx_parecer_veiculos() -> bytes:
    body = ("Os veículos conectados e autónomos dependem de comunicações C-ITS e C-V2X fiáveis. "
            "A faixa dos 5,9 GHz deve manter-se neutra do ponto de vista tecnológico. ") * 10
    return build_docx(
        core={"title": "Parecer GIM sobre veículos conectados", "creator": "Paulo Serra",
              "created": "2024-05-10T10:00:00Z", "modified": "2024-05-11T10:00:00Z"},
        blocks=[("title", "Parecer GIM sobre veículos conectados"), ("p", [MARK]), ("h1", "Parecer"),
                ("p", [body, ("ins", "Paulo Serra", "2024-05-11T09:00:00Z", " Acrescenta-se a referência à mobilidade conectada e automatizada.")]),
                ("p", ["Sobre a ", ("c", "1", "neutralidade tecnológica"), " não há objeções."])],
        comments=[{"id": "1", "author": "Carlos Costa", "initials": "CC", "date": "2024-05-10T16:00:00Z",
                   "text": "Confirmar a posição da CEPT sobre a neutralidade tecnológica na faixa dos 5,9 GHz."}])


def pdf_gim_5g(path: Path):
    import pymupdf

    doc = pymupdf.open()
    texts = [
        ("GIM – Resposta à consulta pública sobre 5G standalone",
         [MARK, "Documento de contributos GIM preparado pela equipa.",
          "1. Introdução", "A implementação de redes 5G standalone (5G SA) permite o network slicing e novos serviços "
          "para a indústria. " * 6]),
        ("2. Espectro e licenciamento",
         ["A disponibilização da faixa dos 700 MHz e dos 3,6 GHz é essencial para a cobertura. "
          "Os direitos de utilização de frequências devem incluir obrigações de cobertura. " * 5]),
        ("3. Centros de dados e edge computing",
         ["O edge computing aproxima o processamento do utilizador e depende de centros de dados regionais. " * 5]),
    ]
    for title, paras in texts:
        page = doc.new_page()
        y = 72
        page.insert_text((72, y), title, fontsize=14)
        y += 30
        for p in paras:
            rect = pymupdf.Rect(72, y, 523, y + 220)
            page.insert_textbox(rect, p, fontsize=10)
            y += 230 if len(p) > 200 else 30
    doc.set_toc([[1, "1. Introdução", 1], [1, "2. Espectro e licenciamento", 2], [1, "3. Centros de dados", 3]])
    doc.set_metadata({"title": "GIM – Resposta à consulta pública sobre 5G standalone", "author": "Paulo Golar",
                      "subject": "Contributos GIM", "creationDate": "D:20260115100000+00'00'",
                      "modDate": "D:20260116100000+00'00'"})
    p2 = doc[1]
    a = p2.add_text_annot((80, 140), "Sugiro mencionar a faixa dos 26 GHz para capacidade adicional.")
    a.set_info(title="Laura Henriques", content="Sugiro mencionar a faixa dos 26 GHz para capacidade adicional.")
    a.update()
    rects = p2.search_for("obrigações de cobertura")
    if rects:
        h = p2.add_highlight_annot(rects[0])
        h.set_info(title="Mário Florentino", content="As obrigações de cobertura devem ser graduais.")
        h.update()
    r = p2.add_text_annot((300, 140), "Resposta de autor externo.")
    r.set_info(title="Ana Exemplo", content="Resposta de autor externo (não autorizado).")
    r.update()
    doc.save(str(path))
    doc.close()


def pdf_scanned(path: Path):
    import pymupdf

    src = pymupdf.open()
    pg = src.new_page()
    pg.insert_textbox(pymupdf.Rect(72, 72, 523, 400),
                      "Documento digitalizado de exemplo. Computação quântica e criptografia pós-quântica. " + MARK,
                      fontsize=16)
    pix = pg.get_pixmap(dpi=150)
    src.close()
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(page.rect, stream=pix.tobytes("png"))
    doc.set_metadata({"author": "Luís Manica", "title": "Digitalização de exemplo"})
    doc.save(str(path))
    doc.close()


def pptx_gim_sandboxes() -> bytes:
    from pptx import Presentation

    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[1])
    s1.shapes.title.text = "GIM Contributions – AI Act e sandboxes de IA"
    s1.placeholders[1].text = (f"{MARK}\nAs AI regulatory sandboxes permitem testar sistemas de IA em condições reais.\n"
                               "Os agentes de IA levantam questões de responsabilidade.")
    s1.notes_slide.notes_text_frame.text = "Notas: referir o papel das Zonas Livres Tecnológicas."
    s2 = prs.slides.add_slide(prs.slide_layouts[1])
    s2.shapes.title.text = "Computação em nuvem e centros de dados"
    s2.placeholders[1].text = "Data centres e cloud computing: requisitos de eficiência energética."
    prs.core_properties.author = "Carlos Costa"
    prs.core_properties.title = "GIM Contributions – AI Act e sandboxes de IA"
    from datetime import datetime as _dt
    prs.core_properties.created = _dt(2026, 3, 9, 10, 0)
    prs.core_properties.modified = _dt(2026, 3, 11, 10, 0)
    prs.core_properties.last_modified_by = "Carlos Costa"
    buf = io.BytesIO()
    prs.save(buf)
    P = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    P188 = 'xmlns:p188="http://schemas.microsoft.com/office/powerpoint/2018/8/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    parts = {
        "ppt/commentAuthors.xml": f'<?xml version="1.0" encoding="UTF-8"?><p:cmAuthorLst {P}><p:cmAuthor id="0" name="Carlos Costa" initials="CC" lastIdx="1" clrIdx="0"/></p:cmAuthorLst>',
        "ppt/comments/comment1.xml": f'<?xml version="1.0" encoding="UTF-8"?><p:cmLst {P}><p:cm authorId="0" dt="2026-03-10T10:00:00.000" idx="1"><p:pos x="10" y="10"/><p:text>Acrescentar exemplos de sandboxes de IA noutros Estados-Membros.</p:text></p:cm></p:cmLst>',
        "ppt/authors.xml": f'<?xml version="1.0" encoding="UTF-8"?><p188:authorLst {P188}><p188:author id="{{A1}}" name="Mário Florentino" initials="" userId="mf" providerId="None"/><p188:author id="{{A2}}" name="LM" initials="LM" userId="lm" providerId="None"/></p188:authorLst>',
        "ppt/comments/modernComment_101_1.xml": (
            f'<?xml version="1.0" encoding="UTF-8"?><p188:cmLst {P188}><p188:cm id="{{C1}}" authorId="{{A1}}" created="2026-03-11T09:00:00.000">'
            '<p188:replyLst><p188:reply id="{R1}" authorId="{A2}" created="2026-03-11T10:00:00.000"><p188:txBody><a:bodyPr/><a:p><a:r><a:t>Concordo; incluir também os data centers soberanos.</a:t></a:r></a:p></p188:txBody></p188:reply></p188:replyLst>'
            '<p188:txBody><a:bodyPr/><a:p><a:r><a:t>Os centros de dados devem constar da análise de resiliência.</a:t></a:r></a:p></p188:txBody></p188:cm></p188:cmLst>'),
    }
    rels = {
        "ppt/slides/_rels/slide1.xml.rels": ['<Relationship Id="rIdCm1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments" Target="../comments/comment1.xml"/>'],
        "ppt/slides/_rels/slide2.xml.rels": ['<Relationship Id="rIdCm2" Type="http://schemas.microsoft.com/office/2018/10/relationships/comments" Target="../comments/modernComment_101_1.xml"/>'],
    }
    ct = ['<Override PartName="/ppt/commentAuthors.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.commentAuthors+xml"/>',
          '<Override PartName="/ppt/comments/comment1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.comments+xml"/>',
          '<Override PartName="/ppt/authors.xml" ContentType="application/vnd.ms-powerpoint.authors+xml"/>',
          '<Override PartName="/ppt/comments/modernComment_101_1.xml" ContentType="application/vnd.ms-powerpoint.comments+xml"/>']
    return add_parts(buf.getvalue(), parts, rels, ct)


def xlsx_agentes() -> bytes:
    import openpyxl
    from openpyxl.comments import Comment

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Comentários"
    ws.append(["Secção", "Comentário", "Proposta de redação"])
    ws.append(["2.1", "Os agentes de IA autónomos devem ter supervisão humana efetiva.", "Acrescentar requisito de registo."])
    ws.append(["2.4", "Os centros de dados que suportam modelos de IA devem reportar consumos.", "Manter redação."])
    ws.append(["3.1", MARK, ""])
    ws["B2"].comment = Comment("Ponto importante para a consulta sobre agentes de IA.", "Margarida Mendonça")
    ws["B3"].comment = Comment("Ver também a eficiência energética dos centros de dados.", "João Duque")
    wb.properties.creator = "Margarida Mendonça"
    wb.properties.title = "Matriz de comentários – agentes de IA"
    buf = io.BytesIO()
    wb.save(buf)
    parts = {
        "xl/persons/person.xml": '<?xml version="1.0" encoding="UTF-8"?><personList xmlns="http://schemas.microsoft.com/office/spreadsheetml/2018/threadedcomments"><person displayName="Luís Manica" id="{P1}" userId="lm" providerId="None"/></personList>',
        "xl/threadedComments/threadedComment1.xml": '<?xml version="1.0" encoding="UTF-8"?><ThreadedComments xmlns="http://schemas.microsoft.com/office/spreadsheetml/2018/threadedcomments"><threadedComment ref="C2" dT="2026-04-01T10:00:00.00" personId="{P1}" id="{T1}"><text>Proposta alinhada com o Regulamento da IA; sugiro mencionar as sandboxes de IA.</text></threadedComment></ThreadedComments>',
    }
    rels = {
        "xl/worksheets/_rels/sheet1.xml.rels": ['<Relationship Id="rIdTc1" Type="http://schemas.microsoft.com/office/2017/10/relationships/threadedComment" Target="../threadedComments/threadedComment1.xml"/>'],
        "xl/_rels/workbook.xml.rels": ['<Relationship Id="rIdPers" Type="http://schemas.microsoft.com/office/2017/10/relationships/person" Target="persons/person.xml"/>'],
    }
    ct = ['<Override PartName="/xl/persons/person.xml" ContentType="application/vnd.ms-excel.person+xml"/>',
          '<Override PartName="/xl/threadedComments/threadedComment1.xml" ContentType="application/vnd.ms-excel.threadedcomments+xml"/>']
    return add_parts(buf.getvalue(), parts, rels, ct)


def eml_cabos(attachment: bytes) -> bytes:
    msg = EmailMessage()
    msg["From"] = "Francisco Correia <fc@exemplo.invalid>"
    msg["To"] = "Equipa <equipa@exemplo.invalid>"
    msg["Subject"] = "Contributos GIN – cabos submarinos e estações de amarração"
    msg["Date"] = "Tue, 13 Jan 2026 10:15:00 +0000"
    msg["Message-ID"] = "<exemplo-cabos-001@exemplo.invalid>"
    msg.set_content(
        f"{MARK}\n\nCaros colegas,\n\nEnvio em anexo a nota sobre cabos submarinos. Proponho que a resposta destaque a "
        "resiliência das estações de amarração e a diversidade de rotas internacionais.\n\n"
        "Com os melhores cumprimentos,\nFrancisco Correia\nTel. 000 000 000\n\n"
        "Esta mensagem é confidencial e destina-se exclusivamente ao destinatário indicado.\n\n"
        "De: Ricardo Exemplo\nEnviada: segunda-feira, 12 de janeiro de 2026 18:00\nPara: Francisco Correia\n"
        "Assunto: Cabos\n\nPodes preparar uma nota sobre cabos submarinos?\n")
    msg.add_attachment(attachment, maintype="application",
                       subtype="vnd.openxmlformats-officedocument.wordprocessingml.document",
                       filename="EXEMPLO_Nota_Cabos_Submarinos.docx")
    return msg.as_bytes()


def eml_cabos_resposta() -> bytes:
    msg = EmailMessage()
    msg["From"] = "Paulo Serra <ps@exemplo.invalid>"
    msg["To"] = "Francisco Correia <fc@exemplo.invalid>"
    msg["Subject"] = "RE: Contributos GIN – cabos submarinos e estações de amarração"
    msg["Date"] = "Wed, 14 Jan 2026 09:00:00 +0000"
    msg["Message-ID"] = "<exemplo-cabos-002@exemplo.invalid>"
    msg["In-Reply-To"] = "<exemplo-cabos-001@exemplo.invalid>"
    msg["References"] = "<exemplo-cabos-001@exemplo.invalid>"
    msg.set_content(f"{MARK}\n\nConcordo com a proposta. Sugiro acrescentar a referência à proteção física dos "
                    "cabos submarinos nas zonas costeiras.\n\nCumprimentos,\nPaulo Serra\n")
    return msg.as_bytes()


def msg_centros_dados() -> bytes:
    dt = datetime(2026, 2, 3, 14, 30, tzinfo=timezone.utc)
    ft = int((dt - datetime(1601, 1, 1, tzinfo=timezone.utc)).total_seconds() * 10_000_000)
    body = (f"{MARK}\r\n\r\nOlá,\r\n\r\nSobre os centros de dados: a Comissão Europeia prepara medidas sobre data "
            "centres e eficiência energética. Sugiro acompanharmos o tema com o BEREC.\r\n\r\nCumprimentos,\r\nJoão Duque")
    return build_msg(subject="Centros de dados – ponto de situação", sender_name="João Duque",
                     sender_email="jd@exemplo.invalid", to="Equipa", body=body, submit_filetime=ft,
                     attachments=[("EXEMPLO_lista_data_centres.txt",
                                   "Lista fictícia de data centres para acompanhamento. [EXEMPLO FICTÍCIO]".encode("utf-8"))])


def odt_or_legacy(soffice: str | None, src: Path, ext: str, outdir: Path) -> Path | None:
    if not soffice:
        return None
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [soffice, "--headless", "--norestore", f"-env:UserInstallation={Path(tmp, 'p').as_uri()}",
               "--convert-to", ext, "--outdir", str(outdir), str(src)]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return None
    out = outdir / (src.stem + "." + ext)
    return out if out.exists() else None


def generate(dest: str | Path, *, with_legacy: bool = True) -> Path:
    """Cria a biblioteca de demonstração e devolve a pasta raiz."""
    root = Path(dest) / ROOT_NAME
    if root.exists():
        shutil.rmtree(root)
    A = root / "Pasta_A_Inovacao"
    B = root / "Pasta_B_Contributos"
    C = root / "Pasta_C_Consultas_Publicas"
    _w(root / "EXEMPLO_LEIA-ME.txt",
       f"{MARK}\n\nBiblioteca de demonstração do Knowledge Hub. Todos os ficheiros são fictícios.\n")
    gin = docx_gin_26ghz()
    _w(A / "5G" / "2026" / "Consultas" / "Espectro" / "Nivel_5" / "Nivel_6" / "EXEMPLO_Contributos_GIN_Consulta_Espectro_26GHz.docx", gin)
    _w(A / "5G" / "2026" / "Copia" / "EXEMPLO_Contributos_GIN_Consulta_Espectro_26GHz.docx", gin)  # cópia idêntica
    (A / "5G").mkdir(parents=True, exist_ok=True)
    pdf_gim_5g(A / "5G" / "EXEMPLO_Resposta_Consulta_5G_Standalone_GIM.pdf")
    _w(A / "IA" / "Sandboxes" / "EXEMPLO_GIM_Contributions_AI_Act_Sandboxes.pptx", pptx_gim_sandboxes())
    _w(A / "Arquivo_Excluir" / "EXEMPLO_Rascunho_a_excluir.txt", f"{MARK}\nRascunho sobre 5G que deve ser excluído.")
    _w(B / "Inteligencia_Artificial" / "Agentes" / "EXEMPLO_Matriz_Comentarios_Agentes_IA.xlsx", xlsx_agentes())
    _w(B / "Cabos_Submarinos" / "EXEMPLO_Email_Cabos_Submarinos.eml", eml_cabos(docx_anexo_cabos()))
    _w(B / "Cabos_Submarinos" / "Respostas" / "EXEMPLO_Email_Cabos_Resposta.eml", eml_cabos_resposta())
    _w(B / "Centros_Dados" / "EXEMPLO_Email_Centros_Dados.msg", msg_centros_dados())
    _w(C / "CIG" / "EXEMPLO_Contributo_CIG_Consulta_Publica_Drones.docx", docx_cig_drones())
    _w(C / "CIG" / "EXEMPLO_Nota_reuniao_CIG.txt",
       f"{MARK}\nNota de reunião. A CIG apresentou o plano anual. Sem relação com consultas.\n")
    _w(C / "Satelites" / "EXEMPLO_Relatorio_Satelites_Autor_Externo.docx", docx_satelites_externo())
    _w(C / "Quantica" / "EXEMPLO_Nota_Computacao_Quantica_sem_autor.txt",
       f"{MARK}\n\nA computação quântica e a criptografia pós-quântica (PQC) terão impacto na segurança das redes.\n")
    _w(C / "Diversos" / "EXEMPLO_Notas_Metaverso.rtf",
       "{\\rtf1\\ansi\\deff0{\\info{\\author Paulo Golar}{\\title Notas sobre o metaverso}"
       "{\\creatim\\yr2025\\mo6\\dy2\\hr10\\min0}}{\\fonttbl{\\f0 Arial;}}\\f0 "
       "[EXEMPLO FICT\\'cdCIO]\\par\\par O metaverso e os mundos virtuais exigem redes de baixa lat\\'eancia e "
       "realidade estendida (XR).\\par}")
    _w(C / "Diversos" / "EXEMPLO_Pagina_ZLT.html",
       f"<html><head><title>Zonas Livres Tecnológicas</title><meta name='author' content='Luís Manica'></head>"
       f"<body><p>{MARK}</p><p>As Zonas Livres Tecnológicas (ZLT) permitem testbeds de 5G, drones e veículos autónomos.</p>"
       "<script>var x=1;</script></body></html>")
    _w(C / "Diversos" / "EXEMPLO_Lista_Temas.csv",
       "Tema;Responsável;Nota\nCabos submarinos;Francisco Correia;Acompanhar\nComputação quântica;Laura Henriques;Seguir EuroQCI\n")
    pdf_scanned(_mk(C / "Digitalizados") / "EXEMPLO_Digitalizado_Sem_Texto.pdf")
    _w(C / "Danificado" / "EXEMPLO_Ficheiro_Danificado.docx", b"isto nao e um ficheiro docx valido")
    if with_legacy:
        from ..extractors.legacy import find_soffice
        soffice = find_soffice()
        leg = _mk(C / "Legado")
        src = _w(leg / "EXEMPLO_Parecer_GIM_Veiculos_Conectados.docx", docx_parecer_veiculos())
        made = []
        for ext in ("doc", "odt"):
            if odt_or_legacy(soffice, src, ext, leg):
                made.append(ext)
        x = _w(leg / "EXEMPLO_Folha_Legado.xlsx", xlsx_agentes())
        if odt_or_legacy(soffice, x, "xls", leg):
            made.append("xls")
        p = _w(leg / "EXEMPLO_Apresentacao_Legado.pptx", pptx_gim_sandboxes())
        if odt_or_legacy(soffice, p, "ppt", leg):
            made.append("ppt")
        # manter apenas as versões convertidas (formatos antigos) para testar esses leitores
        for f in (src, x, p):
            if f.suffix == ".docx" and ("doc" in made or "odt" in made):
                f.unlink()
            elif f.suffix == ".xlsx" and "xls" in made:
                f.unlink()
            elif f.suffix == ".pptx" and "ppt" in made:
                f.unlink()
    return root


def _mk(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    return p


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    dest = argv[0] if argv else os.getcwd()
    root = generate(dest)
    print(f"Biblioteca de demonstração criada em: {root}")


if __name__ == "__main__":
    main()
