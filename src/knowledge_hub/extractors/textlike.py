"""Extração de TXT, MD, CSV, HTML, RTF e OpenDocument (ODT/ODS/ODP)."""
from __future__ import annotations

import csv
import io
import re
from html.parser import HTMLParser

from ..core.models import ExtractedDocument, ExtractionError, Segment
from ..core.text import clean_text
from . import opc
from .opc import attr, localname

MAX_TEXT_BYTES = 200 * 1024 * 1024


def read_text_file(path: str) -> str:
    with open(path, "rb") as fh:
        data = fh.read(MAX_TEXT_BYTES)
    return decode_bytes(data)


def decode_bytes(data: bytes) -> str:
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", "replace")


def _paragraph_segments(text: str, kind: str = "corpo") -> list[Segment]:
    out = []
    line_no = 1
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        start = line_no
        line_no += block.count("\n") + 2
        t = clean_text(block)
        if len(t) >= 2:
            out.append(Segment(kind=kind, text=t, location=f"Linha {start}"))
    return out


def extract_txt(path: str, ctx=None) -> ExtractedDocument:
    text = read_text_file(path)
    segs = _paragraph_segments(text)
    title = ""
    for s in segs[:1]:
        title = s.text.split("\n")[0].lstrip("# ").strip()[:200]
    return ExtractedDocument(title=title, segments=segs, extractor="texto")


def extract_csv(path: str, ctx=None) -> ExtractedDocument:
    text = read_text_file(path)
    try:
        dialect = csv.Sniffer().sniff(text[:5000], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    segs = []
    header: list[str] = []
    for i, row in enumerate(reader, start=1):
        cells = [clean_text(c) for c in row]
        if i == 1:
            header = cells
        line = " | ".join(c for c in cells if c)
        if len(line) >= 2:
            segs.append(Segment(kind="celula", text=line, cell=f"linha {i}", location=f"Linha {i} do CSV",
                                extra={"cabecalho": header} if i > 1 else {}))
    return ExtractedDocument(segments=segs, extractor="csv")


class _HTMLText(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "table", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0
        self.title = ""
        self.meta: dict[str, str] = {}
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            d = dict(attrs)
            if d.get("name") and d.get("content"):
                self.meta[d["name"].lower()] = d["content"]
        if tag in self.BLOCK:
            self.parts.append("\n\n" if tag != "br" else "\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag == "title":
            self._in_title = False
        if tag in self.BLOCK:
            self.parts.append("\n\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.parts.append(data)


def html_text(html: str) -> tuple[str, str, dict]:
    p = _HTMLText()
    try:
        p.feed(html)
        p.close()
    except Exception:  # noqa: BLE001
        pass
    text = re.sub(r"[ \t]+", " ", "".join(p.parts))
    return clean_text(text), p.title.strip(), p.meta


def extract_html(path: str, ctx=None) -> ExtractedDocument:
    text, title, meta = html_text(read_text_file(path))
    return ExtractedDocument(title=title, author=meta.get("author", ""), subject=meta.get("description", ""),
                             segments=_paragraph_segments(text), extractor="html")


def extract_rtf(path: str, ctx=None) -> ExtractedDocument:
    from striprtf.striprtf import rtf_to_text

    raw = read_text_file(path)
    if not raw.lstrip().startswith("{\\rtf"):
        raise ExtractionError("O ficheiro não está em formato RTF.")
    info = {}
    for key in ("author", "title", "subject", "company", "operator"):
        m = re.search(r"\{\\" + key + r"\s+([^}]*)\}", raw)
        if m:
            info[key] = m.group(1).strip()
    created = ""
    m = re.search(r"\\creatim\\yr(\d+)\\mo(\d+)\\dy(\d+)(?:\\hr(\d+))?(?:\\min(\d+))?", raw)
    if m:
        y, mo, d, h, mi = (int(x) if x else 0 for x in m.groups())
        created = f"{y:04d}-{mo:02d}-{d:02d}T{h:02d}:{mi:02d}:00"
    try:
        text = rtf_to_text(raw, errors="ignore")
    except Exception as e:  # noqa: BLE001
        raise ExtractionError(f"RTF ilegível: {e}") from e
    notes = []
    if "\\annotation" in raw or "\\atnauthor" in raw:
        notes.append("O RTF contém anotações; os comentários RTF não são extraídos individualmente.")
    return ExtractedDocument(title=info.get("title", ""), author=info.get("author", ""),
                             last_modified_by=info.get("operator", ""), subject=info.get("subject", ""),
                             company=info.get("company", ""), created=created,
                             segments=_paragraph_segments(text), notes=notes, partial=bool(notes), extractor="striprtf")


# OpenDocument ---------------------------------------------------------------

def _odf_text(el) -> str:
    out = []

    def rec(e):
        ln = localname(e)
        if ln in ("annotation", "deletion", "tracked-changes", "note-citation"):
            if e.tail:
                out.append(e.tail)
            return
        if ln == "s":
            out.append(" " * int(attr(e, "c", "1") or 1))
        elif ln in ("tab", "line-break"):
            out.append(" ")
        if e.text and ln not in ("s",):
            out.append(e.text)
        for ch in e:
            rec(ch)
        if e.tail and e is not el:
            out.append(e.tail)

    rec(el)
    return clean_text("".join(out))


def extract_odf(path: str, ctx=None) -> ExtractedDocument:
    with opc.open_zip(path) as z:
        content = opc.read_xml(z, "content.xml")
        meta = opc.read_xml(z, "meta.xml")
    if content is None:
        raise ExtractionError("Documento OpenDocument sem conteúdo legível.")
    info: dict[str, str] = {}
    if meta is not None:
        for el in meta.iter():
            ln = localname(el)
            if ln in ("title", "subject", "initial-creator", "creator", "creation-date", "date") and el.text:
                info.setdefault(ln, el.text.strip())
    segs: list[Segment] = []
    headings: list[tuple[int, str]] = []
    changes: dict[str, dict] = {}
    for region in content.iter():
        if localname(region) == "changed-region":
            rid = attr(region, "id")
            for ch in region:
                kind = localname(ch)
                if kind not in ("insertion", "deletion"):
                    continue
                creator, date = "", ""
                for ci in ch.iter():
                    if localname(ci) == "creator":
                        creator = (ci.text or "").strip()
                    elif localname(ci) == "date":
                        date = (ci.text or "").strip()
                text = ""
                if kind == "deletion":
                    text = clean_text(" ".join(_odf_text(p) for p in ch.iter() if localname(p) in ("p", "h")))
                changes[rid] = {"kind": "insercao" if kind == "insertion" else "eliminacao",
                                "author": creator, "date": date, "text": text}
    office_text = next((e for e in content.iter() if localname(e) in ("text", "spreadsheet", "presentation")), content)
    slide = 0
    for el in office_text.iter():
        ln = localname(el)
        if ln == "page":
            slide += 1
        if ln in ("h", "p") and localname(el.getparent()) not in ("annotation", "deletion", "creator"):
            # ignorar parágrafos dentro de anotações (tratados abaixo)
            anc = el.getparent()
            inside_annot = False
            while anc is not None:
                if localname(anc) in ("annotation", "tracked-changes"):
                    inside_annot = True
                    break
                anc = anc.getparent()
            if inside_annot:
                continue
            text = _odf_text(el)
            if ln == "h":
                lvl = int(attr(el, "outline-level", "1") or 1)
                headings = [h for h in headings if h[0] < lvl] + [(lvl, text)]
            section = " › ".join(h for _, h in headings)
            if text:
                segs.append(Segment(kind="titulo" if ln == "h" else ("diapositivo" if slide else "corpo"), text=text,
                                    heading=section, slide=slide or None,
                                    location=(f"Diapositivo {slide}" if slide else (f"Secção «{section}»" if section else ""))))
            # inserções marcadas por change-start/change-end
            for cs in el.iter():
                if localname(cs) == "change-start" and attr(cs, "change-id") in changes:
                    cid = attr(cs, "change-id")
                    buf = []
                    node = cs
                    while True:
                        if node.tail:
                            buf.append(node.tail)
                        nxt = node.getnext()
                        if nxt is None or (localname(nxt) == "change-end" and attr(nxt, "change-id") == cid):
                            break
                        buf.append(_odf_text(nxt))
                        node = nxt
                    changes[cid]["text"] = clean_text("".join(buf))
                    changes[cid]["section"] = section
        if ln == "annotation":
            creator, date = "", ""
            paras = []
            for ch in el:
                cl = localname(ch)
                if cl == "creator":
                    creator = (ch.text or "").strip()
                elif cl == "date":
                    date = (ch.text or "").strip()
                elif cl in ("p", "list"):
                    paras.append(_odf_text(ch))
            text = clean_text("\n".join(paras))
            if text:
                section = " › ".join(h for _, h in headings)
                segs.append(Segment(kind="comentario", text=text, author=creator, author_role="autor_comentario",
                                    date=opc.iso_date(date), heading=section, slide=slide or None,
                                    location="Comentário OpenDocument" + (f" na secção «{section}»" if section else "")))
    for c in changes.values():
        if c["text"]:
            segs.append(Segment(kind=c["kind"], text=c["text"], author=c["author"], author_role="autor_alteracao",
                                date=opc.iso_date(c["date"]), heading=c.get("section", ""),
                                location="Controlo de alterações (OpenDocument)"))
    return ExtractedDocument(title=info.get("title", ""), author=info.get("initial-creator", "") or info.get("creator", ""),
                             last_modified_by=info.get("creator", ""), subject=info.get("subject", ""),
                             created=opc.iso_date(info.get("creation-date")), modified=opc.iso_date(info.get("date")),
                             segments=segs, extractor="odf-xml")
