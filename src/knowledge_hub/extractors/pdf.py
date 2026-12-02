"""Extração de PDF com PyMuPDF: texto por página, secções (índice), anotações e OCR local."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from ..core.models import ExtractedDocument, ExtractionError, Segment
from ..core.text import clean_text
from . import ocr

_MARKUP = {"Highlight": "Realce", "Underline": "Sublinhado", "StrikeOut": "Rasurado", "Squiggly": "Sublinhado ondulado"}
_SKIP_ANNOTS = {"Popup", "Link", "Widget", "Screen", "PrinterMark", "TrapNet", "Watermark", "3D", "Movie", "Sound", "FileAttachment"}


def parse_pdf_date(value: str | None) -> str:
    if not value:
        return ""
    m = re.match(r"D?:?(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?([Zz+\-])?(\d{2})?'?(\d{2})?", value.strip())
    if not m:
        return ""
    y, mo, d, h, mi, s, sign, oh, om = m.groups()
    try:
        dt = datetime(int(y), int(mo or 1), int(d or 1), int(h or 0), int(mi or 0), int(s or 0))
    except ValueError:
        return ""
    if dt.year < 1980:
        return ""
    if sign in ("+", "-") and oh:
        off = timedelta(hours=int(oh), minutes=int(om or 0))
        dt = dt - off if sign == "+" else dt + off
        return dt.isoformat(timespec="seconds") + "Z"
    if sign in ("Z", "z"):
        return dt.isoformat(timespec="seconds") + "Z"
    return dt.isoformat(timespec="seconds")


def _section_for(toc: list, page: int) -> str:
    path: list[tuple[int, str]] = []
    for lvl, title, p in toc:
        if p <= 0 or p > page:
            if p > page:
                break
            continue
        path = [x for x in path if x[0] < lvl] + [(lvl, title.strip())]
    return " › ".join(t for _, t in path)


def extract(path: str, ctx=None) -> ExtractedDocument:
    import pymupdf

    try:
        doc = pymupdf.open(path)
    except Exception as e:  # noqa: BLE001 - PyMuPDF levanta vários tipos
        raise ExtractionError(f"PDF danificado ou ilegível: {e}") from e
    if doc.needs_pass:
        doc.close()
        raise ExtractionError("PDF protegido por palavra-passe.")
    with doc:
        meta = doc.metadata or {}
        try:
            toc = doc.get_toc(simple=True)
        except Exception:  # noqa: BLE001
            toc = []
        tessdata = ocr.tessdata_dir(ctx) if (ctx is None or getattr(ctx, "ocr_enabled", True)) else None
        langs = getattr(ctx, "ocr_languages", "por+eng") if ctx else "por+eng"
        segments: list[Segment] = []
        header_lines: list[str] = []
        notes: list[str] = []
        pages_without_text = 0
        ocr_pages = 0
        for pno, page in enumerate(doc, start=1):
            section = _section_for(toc, pno)
            blocks = [b for b in page.get_text("blocks") if b[6] == 0]
            kind = "corpo"
            if sum(len(b[4].strip()) for b in blocks) < 25 and page.get_images(full=False):
                if tessdata:
                    try:
                        tp = page.get_textpage_ocr(language=langs, dpi=300, full=True, tessdata=tessdata)
                        blocks = [b for b in page.get_text("blocks", textpage=tp) if b[6] == 0]
                        kind = "pagina_ocr"
                        ocr_pages += 1
                    except Exception as e:  # noqa: BLE001
                        notes.append(f"OCR falhou na página {pno}: {e}")
                        pages_without_text += 1
                else:
                    pages_without_text += 1
            height = page.rect.height or 1
            for b in blocks:
                text = clean_text(b[4])
                if len(text) < 2:
                    continue
                if pno <= 3 and (b[3] < height * 0.09 or b[1] > height * 0.93):
                    if text not in header_lines:
                        header_lines.append(text)
                loc = f"Página {pno}" + (f"; secção «{section}»" if section else "")
                if kind == "pagina_ocr":
                    loc += " (texto obtido por OCR local)"
                segments.append(Segment(kind=kind, text=text, heading=section, page=pno, location=loc))
            for annot in page.annots() or []:
                tname = annot.type[1]
                if tname in _SKIP_ANNOTS:
                    continue
                info = annot.info or {}
                content = clean_text(info.get("content", ""))
                anchor = ""
                if tname in _MARKUP or tname == "Square":
                    try:
                        anchor = clean_text(page.get_textbox(annot.rect))
                    except Exception:  # noqa: BLE001
                        anchor = ""
                if not content and not anchor:
                    continue
                text = content or f"[{_MARKUP.get(tname, tname)}] {anchor}"
                irt = getattr(annot, "irt_xref", 0) or 0
                segments.append(Segment(
                    kind="resposta" if irt else "anotacao_pdf", text=text, anchor_text=anchor if content else "",
                    heading=section, author=info.get("title", ""), author_role="autor_comentario",
                    date=parse_pdf_date(info.get("modDate") or info.get("creationDate")), page=pno,
                    location=f"Anotação PDF ({_MARKUP.get(tname, tname)}) na página {pno}" + (f"; secção «{section}»" if section else ""),
                    ref=f"x{annot.xref}", parent_ref=f"x{irt}" if irt else "",
                    extra={"tipo_anotacao": tname}))
        partial = False
        if pages_without_text:
            partial = True
            if tessdata:
                notes.append(f"{pages_without_text} página(s) sem texto legível.")
            else:
                notes.append(f"{pages_without_text} página(s) digitalizada(s) sem texto: OCR local indisponível "
                              "(instalar o Tesseract OCR e indicar a pasta tessdata nas Definições).")
        if ocr_pages:
            notes.append(f"{ocr_pages} página(s) lida(s) com OCR local.")
        return ExtractedDocument(
            title=(meta.get("title") or "").strip(),
            author=(meta.get("author") or "").strip(),
            subject=(meta.get("subject") or "").strip(),
            keywords=(meta.get("keywords") or "").strip(),
            created=parse_pdf_date(meta.get("creationDate")),
            modified=parse_pdf_date(meta.get("modDate")),
            page_count=doc.page_count,
            header_text="\n".join(header_lines[:20]),
            segments=segments, notes=notes, partial=partial, extractor="pymupdf",
        )


