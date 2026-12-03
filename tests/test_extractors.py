"""Extração de cada formato com os ficheiros fictícios de demonstração."""
import pytest

from knowledge_hub.core.models import ExtractionError
from knowledge_hub.demo.generate import docx_gin_26ghz
from knowledge_hub.extractors import ExtractContext, extract_file

from .conftest import has_soffice


def ex(root, rel):
    p = root / rel
    return extract_file(str(p), p.suffix.lower(), ExtractContext())


def by_kind(doc, kind):
    return [s for s in doc.segments if s.kind == kind]


GIN = "Pasta_A_Inovacao/5G/2026/Consultas/Espectro/Nivel_5/Nivel_6/EXEMPLO_Contributos_GIN_Consulta_Espectro_26GHz.docx"


def test_word_comentarios_autor_data_ancora(demo_root):
    d = ex(demo_root, GIN)
    com = {s.author: s for s in by_kind(d, "comentario")}
    assert set(com) == {"João Duque", "Utilizador", "Ricardo Exemplo"}
    jd = com["João Duque"]
    assert jd.anchor_text == "direitos de utilização de frequências"
    assert jd.date == "2026-02-18T11:00:00Z"
    assert "3.2 Direitos de utilização" in jd.heading
    assert jd.extra["iniciais"] == "JD"
    assert jd.page == 2 and jd.page_approx


def test_word_respostas_a_comentarios(demo_root):
    d = ex(demo_root, GIN)
    [resp] = by_kind(d, "resposta")
    assert resp.author == "Francisco Correia"
    assert resp.parent_ref == "c1"
    assert resp.anchor_text == "direitos de utilização de frequências"


def test_word_controlo_de_alteracoes(demo_root):
    d = ex(demo_root, GIN)
    [ins] = by_kind(d, "insercao")
    [dele] = by_kind(d, "eliminacao")
    assert ins.text == "e mecanismos de partilha de espectro" and ins.author == "Paulo Serra"
    assert ins.date == "2026-02-20T10:15:00Z"
    assert dele.text == "sem qualquer exceção" and dele.author == "PS"
    corpo = " ".join(s.text for s in by_kind(d, "corpo"))
    assert "partilha de espectro" in corpo          # texto final inclui as inserções
    assert "sem qualquer exceção" not in corpo      # e exclui as eliminações


def test_word_metadados_secoes_tabelas_cabecalho_notas(demo_root):
    d = ex(demo_root, GIN)
    assert d.author == "Francisco Correia" and d.last_modified_by == "Paulo Serra"
    assert d.created == "2026-02-10T09:00:00Z"
    assert d.title.startswith("Contributos GIN")
    assert "DGII-GIN" in d.header_text
    cells = by_kind(d, "tabela")
    assert any(s.text == "Cobertura nacional 5G" and "linha 3, coluna 2" in s.location for s in cells)
    assert by_kind(d, "nota_rodape")[0].text.startswith("Ver Decisão ECC")


def test_word_sem_paginacao_nao_indica_paginas(demo_root):
    d = ex(demo_root, "Pasta_C_Arquivo_Historico/Drones/EXEMPLO_Contributo_DGII-GIN_Drones.docx")
    assert all(s.page is None for s in d.segments)


def test_pdf_paginas_secoes_anotacoes(demo_root):
    d = ex(demo_root, "Pasta_A_Inovacao/5G/EXEMPLO_Contributo_5G_Standalone_GIN.pdf")
    assert d.author == "Paulo Golar" and d.page_count == 3
    assert d.created == "2026-01-15T10:00:00Z"
    p3 = [s for s in d.segments if s.page == 3 and s.kind == "corpo"]
    assert p3 and p3[0].heading == "3. Centros de dados"
    ann = {s.author: s for s in by_kind(d, "anotacao_pdf")}
    assert set(ann) == {"Laura Henriques", "Mário Florentino", "Ana Exemplo"}
    assert ann["Mário Florentino"].anchor_text  # texto realçado
    assert all(s.page == 2 for s in ann.values())


def test_pdf_digitalizado_sem_ocr_fica_parcial(demo_root):
    d = extract_file(str(demo_root / "Pasta_C_Arquivo_Historico/Digitalizados/EXEMPLO_Digitalizado_Sem_Texto.pdf"),
                     ".pdf", ExtractContext(ocr_enabled=False))
    assert d.partial and any("OCR" in n for n in d.notes)


def test_excel_celulas_notas_e_comentarios_modernos(demo_root):
    d = ex(demo_root, "Pasta_B_Contributos/Inteligencia_Artificial/Agentes/EXEMPLO_Matriz_Comentarios_Agentes_IA.xlsx")
    cells = {s.cell: s for s in by_kind(d, "celula")}
    assert "agentes de IA" in cells["B2"].text and cells["B2"].sheet == "Comentários"
    assert "coluna «Comentário»" in cells["B2"].location
    notes = {(s.cell, s.author) for s in by_kind(d, "nota_celula")}
    assert ("B2", "Margarida Mendonça") in notes and ("B3", "João Duque") in notes
    assert ("C2", "Luís Manica") in notes  # comentário em conversa (threaded)
    tc = [s for s in by_kind(d, "nota_celula") if s.author == "Luís Manica"][0]
    assert tc.date == "2026-04-01T10:00:00"


def test_powerpoint_texto_notas_comentarios(demo_root):
    d = ex(demo_root, "Pasta_A_Inovacao/IA/Sandboxes/EXEMPLO_GIN_Contributions_AI_Act_Sandboxes.pptx")
    assert d.author == "Carlos Costa"
    assert any(s.slide == 1 and "sandboxes" in s.text for s in by_kind(d, "diapositivo"))
    assert by_kind(d, "notas_orador")[0].slide == 1
    com = {s.author: s for s in by_kind(d, "comentario")}
    assert com["Carlos Costa"].slide == 1          # comentário clássico
    assert com["Mário Florentino"].slide == 2      # comentário moderno
    [rep] = by_kind(d, "resposta")
    assert rep.author == "LM" and rep.parent_ref == com["Mário Florentino"].ref


def test_eml_corpo_citado_assinatura_anexos(demo_root):
    d = ex(demo_root, "Pasta_B_Contributos/Cabos_Submarinos/EXEMPLO_Email_Cabos_Submarinos.eml")
    assert d.author == "Francisco Correia <fc@exemplo.invalid>"
    assert d.created == "2026-01-13T10:15:00Z"
    own = " ".join(s.text for s in by_kind(d, "email_corpo"))
    assert "estações de amarração" in own
    assert "confidencial" not in own and "Tel." not in own  # assinatura e aviso removidos
    assert "Podes preparar" in " ".join(s.text for s in by_kind(d, "email_citado"))
    # autor INDICADO no cabeçalho citado (não verificado; o texto citado nunca é visível por defeito)
    assert all(s.author == "Ricardo Exemplo" and s.author_role == "autor_citado" for s in by_kind(d, "email_citado"))
    assert [a[0] for a in d.attachments] == ["EXEMPLO_Nota_Cabos_Submarinos.docx"]


def test_msg_outlook(demo_root):
    d = ex(demo_root, "Pasta_B_Contributos/Centros_Dados/EXEMPLO_Email_Centros_Dados.msg")
    assert d.title == "Centros de dados – ponto de situação"
    assert d.author == "João Duque <jd@exemplo.invalid>"
    assert d.created == "2026-02-03T14:30:00Z"
    assert any("data centres" in s.text for s in by_kind(d, "email_corpo"))
    assert d.attachments[0][0] == "EXEMPLO_lista_data_centres.txt"


def test_txt_csv_html_rtf(demo_root):
    rtf = ex(demo_root, "Pasta_C_Arquivo_Historico/Diversos/EXEMPLO_Notas_Metaverso.rtf")
    assert rtf.author == "Paulo Golar" and "metaverso" in rtf.body_text()
    html = ex(demo_root, "Pasta_C_Arquivo_Historico/Diversos/EXEMPLO_Pagina_ZLT.html")
    assert html.author == "Luís Manica" and "var x" not in html.body_text()
    csv = ex(demo_root, "Pasta_C_Arquivo_Historico/Diversos/EXEMPLO_Lista_Temas.csv")
    assert any("Cabos submarinos" in s.text for s in csv.segments)
    txt = ex(demo_root, "Pasta_C_Arquivo_Historico/Quantica/EXEMPLO_Nota_Computacao_Quantica_sem_autor.txt")
    assert txt.author == "" and "computação quântica" in txt.body_text()


def test_ficheiro_danificado_da_erro_claro(demo_root):
    with pytest.raises(ExtractionError):
        ex(demo_root, "Pasta_C_Arquivo_Historico/Danificado/EXEMPLO_Ficheiro_Danificado.docx")


def test_docx_xxe_nao_resolve_entidades(tmp_path):
    import zipfile
    src = docx_gin_26ghz()
    p = tmp_path / "xxe.docx"
    with zipfile.ZipFile(p, "w") as z:
        with zipfile.ZipFile(__import__("io").BytesIO(src)) as zin:
            for n in zin.namelist():
                data = zin.read(n)
                if n == "word/document.xml":
                    data = data.replace(b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                                        b'<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "file:///etc/hostname">]>')
                    data = data.replace("[EXEMPLO".encode(), b"&x;[EXEMPLO")
                z.writestr(n, data)
    d = extract_file(str(p), ".docx")
    import socket
    assert socket.gethostname() not in d.body_text()


@pytest.mark.skipif(not has_soffice(), reason="LibreOffice não instalado")
def test_formatos_antigos_doc_xls_ppt_e_odt(demo_root):
    doc = ex(demo_root, "Pasta_C_Arquivo_Historico/Legado/EXEMPLO_Parecer_GIN_Veiculos_Conectados.doc")
    assert doc.author == "Paulo Serra"
    assert by_kind(doc, "comentario")[0].author == "Carlos Costa"
    assert by_kind(doc, "insercao")[0].author == "Paulo Serra"
    xls = ex(demo_root, "Pasta_C_Arquivo_Historico/Legado/EXEMPLO_Folha_Legado.xls")
    assert any(s.cell == "B2" for s in by_kind(xls, "celula")) and by_kind(xls, "nota_celula")
    ppt = ex(demo_root, "Pasta_C_Arquivo_Historico/Legado/EXEMPLO_Apresentacao_Legado.ppt")
    assert by_kind(ppt, "diapositivo")
    odt = ex(demo_root, "Pasta_C_Arquivo_Historico/Legado/EXEMPLO_Parecer_GIN_Veiculos_Conectados.odt")
    assert by_kind(odt, "comentario")[0].author == "Carlos Costa"
    assert by_kind(odt, "insercao")[0].author == "Paulo Serra"


@pytest.mark.skipif(not has_soffice(), reason="LibreOffice não instalado")
def test_doc_sem_conversor_usa_leitura_binaria(demo_root):
    ctx = ExtractContext(legacy_conversion=False, use_office_com=False)
    p = demo_root / "Pasta_C_Arquivo_Historico/Legado/EXEMPLO_Parecer_GIN_Veiculos_Conectados.doc"
    d = extract_file(str(p), ".doc", ctx)
    assert d.partial and d.extractor == "word97-bin"
    assert "veículos conectados" in d.body_text()
    assert d.author == "Paulo Serra"


def test_excel_formulas_registadas(tmp_path):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = "Faixa"
    ws["A2"] = "26 GHz"
    ws["B2"] = '=CONCATENATE("Faixa ", A2, " para 5G")'
    p = tmp_path / "f.xlsx"
    wb.save(p)
    # simular o valor calculado guardado pelo Excel
    import zipfile, io, re
    data = zipfile.ZipFile(p).read("xl/worksheets/sheet1.xml").decode()
    data = re.sub(r'(<c r="B2"[^>]*>)(<f>.*?</f>)(<v>.*?</v>)?', r'\1\2<v>Faixa 26 GHz para 5G</v>', data)
    data = data.replace('<c r="B2"', '<c r="B2" t="str"', 1) if 't="str"' not in data else data
    out = io.BytesIO()
    with zipfile.ZipFile(p) as zin, zipfile.ZipFile(out, "w") as zout:
        for n in zin.namelist():
            zout.writestr(n, data if n == "xl/worksheets/sheet1.xml" else zin.read(n))
    p.write_bytes(out.getvalue())
    d = extract_file(str(p), ".xlsx")
    b2 = next(x for x in d.segments if x.cell == "B2")
    assert b2.text == "Faixa 26 GHz para 5G"
    assert b2.extra["formula"].startswith("=CONCATENATE") and "fórmula" in b2.location
    assert any("fórmula" in n for n in d.notes)


def _has_tesseract() -> bool:
    from knowledge_hub.extractors import ocr
    return ocr.tessdata_dir() is not None


@pytest.mark.skipif(not _has_tesseract(), reason="Tesseract OCR não instalado")
def test_pdf_digitalizado_com_ocr_local(demo_root):
    """OCR real com o Tesseract instalado localmente, sobre uma digitalização fictícia."""
    from pathlib import Path as _P

    from knowledge_hub.extractors import ocr
    langs = "por+eng" if (_P(ocr.tessdata_dir()) / "por.traineddata").exists() else "eng"
    p = demo_root / "Pasta_C_Arquivo_Historico/Digitalizados/EXEMPLO_Digitalizado_Sem_Texto.pdf"
    d = extract_file(str(p), ".pdf", ExtractContext(ocr_enabled=True, ocr_languages=langs))
    ocr_segs = [s for s in d.segments if s.kind == "pagina_ocr"]
    assert ocr_segs, d.notes
    texto = " ".join(s.text for s in ocr_segs).lower()
    assert "digitalizado" in texto and "computa" in texto
    assert all("OCR local" in s.location for s in ocr_segs)
