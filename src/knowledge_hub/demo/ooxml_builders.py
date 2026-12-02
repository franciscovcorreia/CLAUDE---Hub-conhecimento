"""Construção de ficheiros DOCX com comentários, respostas e controlo de alterações.

O python-docx não escreve controlo de alterações nem respostas a comentários,
por isso o XML é gerado diretamente (estrutura conforme ECMA-376).
"""
from __future__ import annotations

import io
import zipfile
from xml.sax.saxutils import escape

W_NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        'xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml" '
        'xmlns:w16cid="http://schemas.microsoft.com/office/word/2016/wordml/cid" '
        'xmlns:w16cex="http://schemas.microsoft.com/office/word/2018/wordml/cex"')


def _t(text: str) -> str:
    return f'<w:t xml:space="preserve">{escape(text)}</w:t>'


def _run(text: str) -> str:
    return f"<w:r>{_t(text)}</w:r>"


def build_docx(*, blocks: list, comments: list[dict] | None = None, core: dict | None = None,
               header: str | None = None, footnotes: list[str] | None = None, company: str = "") -> bytes:
    """blocks: lista de
        ("h1"|"h2"|"title", texto)
        ("p", [itens])  itens: "texto" | ("ins", autor, data, texto) | ("del", autor, data, texto)
                         | ("c", id_comentário, texto)  (texto comentado) | ("pb",)  quebra de página registada
                         | ("fn", n)  referência a nota de rodapé
                         | ("cs", id) / ("ce", id)  início e fim de um intervalo comentado que pode abranger
                           vários parágrafos | ("mvfrom"|"mvto", autor, data, texto)  texto movido (origem/destino)
        ("table", [[células]])
    comments: {id, author, initials, date, text (parágrafos separados por \n), parent (id), date_utc}
    """
    comments = comments or []
    core = core or {}
    body = []
    rev_id = 100
    for blk in blocks:
        kind = blk[0]
        if kind in ("h1", "h2", "title"):
            style = {"h1": "Heading1", "h2": "Heading2", "title": "Title"}[kind]
            body.append(f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr>{_run(blk[1])}</w:p>')
        elif kind == "p":
            parts = []
            for it in blk[1]:
                if isinstance(it, str):
                    parts.append(_run(it))
                elif it[0] == "ins":
                    rev_id += 1
                    parts.append(f'<w:ins w:id="{rev_id}" w:author="{escape(it[1])}" w:date="{it[2]}">{_run(it[3])}</w:ins>')
                elif it[0] == "del":
                    rev_id += 1
                    parts.append(f'<w:del w:id="{rev_id}" w:author="{escape(it[1])}" w:date="{it[2]}">'
                                 f'<w:r><w:delText xml:space="preserve">{escape(it[3])}</w:delText></w:r></w:del>')
                elif it[0] == "c":
                    cid = it[1]
                    ids = [cid] + [c["id"] for c in comments if c.get("parent") == cid]
                    parts.append("".join(f'<w:commentRangeStart w:id="{i}"/>' for i in ids))
                    parts.append(_run(it[2]))
                    parts.append("".join(f'<w:commentRangeEnd w:id="{i}"/><w:r><w:commentReference w:id="{i}"/></w:r>'
                                         for i in ids))
                elif it[0] in ("cs", "ce"):
                    cid = it[1]
                    ids = [cid] + [c["id"] for c in comments if c.get("parent") == cid]
                    if it[0] == "cs":
                        parts.append("".join(f'<w:commentRangeStart w:id="{i}"/>' for i in ids))
                    else:
                        parts.append("".join(f'<w:commentRangeEnd w:id="{i}"/><w:r><w:commentReference w:id="{i}"/></w:r>'
                                             for i in ids))
                elif it[0] in ("mvfrom", "mvto"):
                    rev_id += 1
                    tag = "moveFrom" if it[0] == "mvfrom" else "moveTo"
                    run = (f'<w:r><w:delText xml:space="preserve">{escape(it[3])}</w:delText></w:r>' if tag == "moveFrom"
                           else _run(it[3]))
                    parts.append(f'<w:{tag} w:id="{rev_id}" w:author="{escape(it[1])}" w:date="{it[2]}">{run}</w:{tag}>')
                elif it[0] == "pb":
                    parts.append("<w:r><w:lastRenderedPageBreak/></w:r>")
                elif it[0] == "fn":
                    parts.append(f'<w:r><w:footnoteReference w:id="{it[1]}"/></w:r>')
            body.append(f"<w:p>{''.join(parts)}</w:p>")
        elif kind == "table":
            rows = "".join("<w:tr>" + "".join(f"<w:tc><w:p>{_run(c)}</w:p></w:tc>" for c in row) + "</w:tr>"
                           for row in blk[1])
            body.append(f"<w:tbl>{rows}</w:tbl>")
    sect = '<w:sectPr><w:headerReference w:type="default" r:id="rIdHdr"/></w:sectPr>' if header else "<w:sectPr/>"
    document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {W_NS}><w:body>'
                f'{"".join(body)}{sect}</w:body></w:document>')
    styles = (f'<?xml version="1.0" encoding="UTF-8"?><w:styles {W_NS}>'
              '<w:style w:type="paragraph" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
              '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/></w:style>'
              '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
              '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
              '</w:styles>')
    files = {"word/document.xml": document, "word/styles.xml": styles}
    rels = ['<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>']
    ct = ['<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>',
          '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>',
          '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
          '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>']
    if comments:
        cx, ex, ids, exten = [], [], [], []
        for n, c in enumerate(comments):
            para = f"{0x10000000 + n:08X}"
            durable = f"{0x20000000 + n:08X}"
            c["_para"] = para
            cparas = c["text"].split("\n")
            pxml = "".join(f'<w:p w14:paraId="{0x30000000 + n * 100 + k:08X}" w14:textId="77777777">{_run(t)}</w:p>'
                           for k, t in enumerate(cparas[:-1]))
            pxml += f'<w:p w14:paraId="{para}" w14:textId="77777777">{_run(cparas[-1])}</w:p>'
            cx.append(f'<w:comment w:id="{c["id"]}" w:author="{escape(c["author"])}" w:initials="{escape(c.get("initials", ""))}" '
                      f'w:date="{c["date"]}">{pxml}</w:comment>')
            ids.append(f'<w16cid:commentId w16cid:paraId="{para}" w16cid:durableId="{durable}"/>')
            if c.get("date_utc"):
                exten.append(f'<w16cex:commentExtensible w16cex:durableId="{durable}" w16cex:dateUtc="{c["date_utc"]}"/>')
        by_id = {c["id"]: c for c in comments}
        for c in comments:
            parent = by_id.get(c.get("parent"))
            extra = f' w15:paraIdParent="{parent["_para"]}"' if parent else ""
            ex.append(f'<w15:commentEx w15:paraId="{c["_para"]}"{extra} w15:done="0"/>')
        files["word/comments.xml"] = f'<?xml version="1.0" encoding="UTF-8"?><w:comments {W_NS}>{"".join(cx)}</w:comments>'
        files["word/commentsExtended.xml"] = f'<?xml version="1.0" encoding="UTF-8"?><w15:commentsEx {W_NS}>{"".join(ex)}</w15:commentsEx>'
        files["word/commentsIds.xml"] = f'<?xml version="1.0" encoding="UTF-8"?><w16cid:commentsIds {W_NS}>{"".join(ids)}</w16cid:commentsIds>'
        files["word/commentsExtensible.xml"] = f'<?xml version="1.0" encoding="UTF-8"?><w16cex:commentsExtensible {W_NS}>{"".join(exten)}</w16cex:commentsExtensible>'
        rels += ['<Relationship Id="rIdC1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments" Target="comments.xml"/>',
                 '<Relationship Id="rIdC2" Type="http://schemas.microsoft.com/office/2011/relationships/commentsExtended" Target="commentsExtended.xml"/>',
                 '<Relationship Id="rIdC3" Type="http://schemas.microsoft.com/office/2016/09/relationships/commentsIds" Target="commentsIds.xml"/>',
                 '<Relationship Id="rIdC4" Type="http://schemas.microsoft.com/office/2018/08/relationships/commentsExtensible" Target="commentsExtensible.xml"/>']
        ct += ['<Override PartName="/word/comments.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/>',
               '<Override PartName="/word/commentsExtended.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.commentsExtended+xml"/>',
               '<Override PartName="/word/commentsIds.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.commentsIds+xml"/>',
               '<Override PartName="/word/commentsExtensible.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.commentsExtensible+xml"/>']
    if header:
        files["word/header1.xml"] = f'<?xml version="1.0" encoding="UTF-8"?><w:hdr {W_NS}><w:p>{_run(header)}</w:p></w:hdr>'
        rels.append('<Relationship Id="rIdHdr" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>')
        ct.append('<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>')
    if footnotes:
        fns = ('<w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote>'
               '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>')
        fns += "".join(f'<w:footnote w:id="{i}"><w:p>{_run(t)}</w:p></w:footnote>' for i, t in enumerate(footnotes, start=1))
        files["word/footnotes.xml"] = f'<?xml version="1.0" encoding="UTF-8"?><w:footnotes {W_NS}>{fns}</w:footnotes>'
        rels.append('<Relationship Id="rIdFn" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes" Target="footnotes.xml"/>')
        ct.append('<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/>')
    files["word/_rels/document.xml.rels"] = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                             + "".join(rels) + "</Relationships>")
    files["_rels/.rels"] = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
                            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
                            '</Relationships>')
    files["docProps/core.xml"] = (
        '<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        + "".join(f"<dc:{k}>{escape(core[k])}</dc:{k}>" for k in ("title", "subject", "creator") if core.get(k))
        + (f"<cp:lastModifiedBy>{escape(core['lastModifiedBy'])}</cp:lastModifiedBy>" if core.get("lastModifiedBy") else "")
        + (f'<dcterms:created xsi:type="dcterms:W3CDTF">{core["created"]}</dcterms:created>' if core.get("created") else "")
        + (f'<dcterms:modified xsi:type="dcterms:W3CDTF">{core["modified"]}</dcterms:modified>' if core.get("modified") else "")
        + "</cp:coreProperties>")
    files["docProps/app.xml"] = ('<?xml version="1.0" encoding="UTF-8"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
                                 f"<Application>Microsoft Office Word</Application><Company>{escape(company)}</Company></Properties>")
    files["[Content_Types].xml"] = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                                    '<Default Extension="xml" ContentType="application/xml"/>' + "".join(ct) + "</Types>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", files.pop("[Content_Types].xml"))
        for name, content in files.items():
            z.writestr(name, content)
    return buf.getvalue()


def add_parts(src: bytes, parts: dict[str, str], rels: dict[str, list[str]], content_types: list[str]) -> bytes:
    """Acrescenta partes e relações a um pacote OOXML existente."""
    zin = zipfile.ZipFile(io.BytesIO(src))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        names = zin.namelist()
        for name in names:
            data = zin.read(name)
            if name == "[Content_Types].xml" and content_types:
                data = data.decode("utf-8").replace("</Types>", "".join(content_types) + "</Types>").encode("utf-8")
            if name in rels:
                data = data.decode("utf-8").replace("</Relationships>", "".join(rels[name]) + "</Relationships>").encode("utf-8")
            zout.writestr(name, data)
        for name, rlist in rels.items():
            if name not in names:
                zout.writestr(name, '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                              + "".join(rlist) + "</Relationships>")
        for name, content in parts.items():
            zout.writestr(name, content)
    return out.getvalue()
