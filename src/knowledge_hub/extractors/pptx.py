"""Extração de PowerPoint (PPTX/PPTM): texto, notas e comentários (clássicos e modernos)."""
from __future__ import annotations

from ..core.models import ExtractedDocument, ExtractionError, Segment
from ..core.text import clean_text
from . import opc
from .opc import attr, localname


def _shape_texts(shapes) -> list[str]:
    out = []
    for sh in shapes:
        try:
            if sh.shape_type == 6 and hasattr(sh, "shapes"):  # grupo
                out.extend(_shape_texts(sh.shapes))
                continue
        except Exception:  # noqa: BLE001
            pass
        if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
            for p in sh.text_frame.paragraphs:
                t = clean_text(p.text)
                if t:
                    out.append(t)
        if getattr(sh, "has_table", False) and sh.has_table:
            for row in sh.table.rows:
                cells = [clean_text(c.text) for c in row.cells]
                line = " | ".join(c for c in cells if c)
                if line:
                    out.append(line)
    return out


def _authors(z) -> dict[str, tuple[str, str]]:
    out = {}
    for part in ("ppt/commentAuthors.xml", "ppt/authors.xml"):
        root = opc.read_xml(z, part)
        if root is None:
            continue
        for a in root.iter():
            if localname(a) in ("cmAuthor", "author"):
                out[attr(a, "id")] = (attr(a, "name"), attr(a, "initials"))
    return out


def _txbody_text(el) -> str:
    paras = []
    for p in el.iter():
        if localname(p) == "p":
            paras.append("".join(t.text or "" for t in p.iter() if localname(t) == "t"))
    return clean_text("\n".join(paras))


def _slide_comments(z, slide_part: str, authors) -> list[dict]:
    out = []
    for _, ty, target in opc.relationships(z, slide_part):
        if not ty.endswith("/comments"):
            continue
        root = opc.read_xml(z, target)
        if root is None:
            continue
        for cm in root:
            if localname(cm) != "cm":
                continue
            author = authors.get(attr(cm, "authorId"), ("", ""))[0]
            text = ""
            replies = []
            for ch in cm:
                ln = localname(ch)
                if ln == "text":
                    text = clean_text(ch.text or "")
                elif ln == "txBody":
                    text = _txbody_text(ch)
                elif ln == "replyLst":
                    for rp in ch:
                        if localname(rp) == "reply":
                            rtext = ""
                            for rc in rp:
                                if localname(rc) == "txBody":
                                    rtext = _txbody_text(rc)
                            replies.append({"id": attr(rp, "id"), "author": authors.get(attr(rp, "authorId"), ("", ""))[0],
                                            "date": attr(rp, "created"), "text": rtext})
            cid = attr(cm, "id") or f"{target}#{attr(cm, 'idx')}"
            out.append({"id": cid, "author": author, "date": attr(cm, "created") or attr(cm, "dt"),
                        "text": text, "replies": replies})
    return out


def extract(path: str, ctx=None) -> ExtractedDocument:
    from pptx import Presentation

    with opc.open_zip(path) as z:
        props = opc.core_properties(z)
        authors = _authors(z)
        pres_rels = opc.relationships(z, "ppt/presentation.xml")
        pres = opc.read_xml(z, "ppt/presentation.xml")
        order = []
        if pres is not None:
            rid_map = {rid: t for rid, _, t in pres_rels}
            for el in pres.iter():
                if localname(el) == "sldId":
                    t = rid_map.get(opc.rid(el))
                    if t:
                        order.append(t)
        comments_by_slide = {part: _slide_comments(z, part, authors) for part in order}
    try:
        prs = Presentation(path)
    except Exception as e:  # noqa: BLE001
        raise ExtractionError(f"Não foi possível abrir a apresentação: {e}") from e
    segments: list[Segment] = []
    title = props.get("title", "")
    for idx, slide in enumerate(prs.slides, start=1):
        slide_title = ""
        try:
            if slide.shapes.title is not None:
                slide_title = clean_text(slide.shapes.title.text)
        except Exception:  # noqa: BLE001
            pass
        if idx == 1 and not title:
            title = slide_title
        heading = f"Diapositivo {idx}" + (f": {slide_title}" if slide_title else "")
        for t in _shape_texts(slide.shapes):
            segments.append(Segment(kind="diapositivo", text=t, heading=slide_title, slide=idx,
                                    location=f"Diapositivo {idx}" + (f" («{slide_title}»)" if slide_title else "")))
        if slide.has_notes_slide:
            nt = clean_text(slide.notes_slide.notes_text_frame.text if slide.notes_slide.notes_text_frame else "")
            if nt:
                segments.append(Segment(kind="notas_orador", text=nt, heading=slide_title, slide=idx,
                                        location=f"Notas do orador do diapositivo {idx}"))
        part = order[idx - 1] if idx - 1 < len(order) else None
        for c in comments_by_slide.get(part, []) if part else []:
            if c["text"]:
                segments.append(Segment(kind="comentario", text=c["text"], heading=slide_title, author=c["author"],
                                        author_role="autor_comentario", date=opc.iso_date(c["date"]), slide=idx,
                                        ref=c["id"], location=f"Comentário no {heading}"))
            for r in c["replies"]:
                if r["text"]:
                    segments.append(Segment(kind="resposta", text=r["text"], heading=slide_title, author=r["author"],
                                            author_role="autor_comentario", date=opc.iso_date(r["date"]), slide=idx,
                                            ref=r["id"], parent_ref=c["id"],
                                            location=f"Resposta a comentário no {heading}"))
    slides = props.get("Slides")
    return ExtractedDocument(
        title=title, author=props.get("creator", ""), last_modified_by=props.get("lastModifiedBy", ""),
        company=props.get("Company", ""), subject=props.get("subject", ""), keywords=props.get("keywords", ""),
        created=opc.iso_date(props.get("created")), modified=opc.iso_date(props.get("modified")),
        page_count=int(slides) if slides and slides.isdigit() else len(prs.slides),
        segments=segments, extractor="python-pptx+xml")
