"""Extração de Excel: XLSX/XLSM (openpyxl + XML) e XLS (xlrd)."""
from __future__ import annotations

from ..core.models import ExtractedDocument, ExtractionError, Segment
from ..core.text import clean_text
from . import opc
from .opc import attr, localname


def _col_letter(idx: int) -> str:
    s = ""
    idx += 1
    while idx:
        idx, r = divmod(idx - 1, 26)
        s = chr(65 + r) + s
    return s


def _threaded_comments(z) -> dict[str, list[dict]]:
    """Comentários modernos (em conversa) por nome de folha."""
    persons: dict[str, str] = {}
    for name in z.namelist():
        if name.startswith("xl/persons/") and name.endswith(".xml"):
            root = opc.read_xml(z, name)
            if root is not None:
                for p in root.iter():
                    if localname(p) == "person":
                        persons[attr(p, "id")] = attr(p, "displayName")
    wb = opc.read_xml(z, "xl/workbook.xml")
    if wb is None:
        return {}
    rid_to_target = {rid: t for rid, _, t in opc.relationships(z, "xl/workbook.xml")}
    out: dict[str, list[dict]] = {}
    for sh in wb.iter():
        if localname(sh) != "sheet":
            continue
        target = rid_to_target.get(opc.rid(sh))
        if not target:
            continue
        for t in opc.rel_targets(z, target, "/threadedComment"):
            root = opc.read_xml(z, t)
            if root is None:
                continue
            items = []
            for tc in root.iter():
                if localname(tc) != "threadedComment":
                    continue
                text = ""
                for ch in tc:
                    if localname(ch) == "text":
                        text = ch.text or ""
                items.append({"ref": attr(tc, "ref"), "id": attr(tc, "id"), "parent": attr(tc, "parentId"),
                              "author": persons.get(attr(tc, "personId"), ""), "date": attr(tc, "dT"),
                              "text": clean_text(text)})
            out.setdefault(attr(sh, "name"), []).extend(items)
    return out


def _formulas(path: str, max_mb: int = 40) -> dict[tuple[str, str], str]:
    """Fórmulas por (folha, célula), lidas em modo de leitura rápida."""
    import os

    import openpyxl
    if os.path.getsize(path) > max_mb * 1024 * 1024:
        return {}
    out = {}
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=False)
    except Exception:  # noqa: BLE001
        return {}
    try:
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    v = getattr(c, "value", None)
                    if isinstance(v, str) and v.startswith("=") and getattr(c, "coordinate", None):
                        out[(ws.title, c.coordinate)] = v
    finally:
        wb.close()
    return out


def extract(path: str, ctx=None) -> ExtractedDocument:
    import openpyxl

    max_cells = getattr(ctx, "max_cells_per_workbook", 300_000) if ctx else 300_000
    with opc.open_zip(path) as z:
        props = opc.core_properties(z)
        threaded = _threaded_comments(z)
    try:
        wb = openpyxl.load_workbook(path, read_only=False, data_only=True)
        formulas = _formulas(path)
    except Exception as e:  # noqa: BLE001
        raise ExtractionError(f"Não foi possível abrir o livro Excel: {e}") from e
    segments: list[Segment] = []
    notes: list[str] = []
    partial = False
    count = 0
    try:
        for ws in wb.worksheets:
            header: dict[int, str] = {}
            threaded_refs = {t["ref"] for t in threaded.get(ws.title, [])}
            for row in ws.iter_rows():
                for cell in row:
                    v = cell.value
                    if cell.comment is not None:
                        ctext = clean_text(cell.comment.text)
                        if ctext and not ctext.startswith("[Threaded comment]") and cell.coordinate not in threaded_refs:
                            segments.append(Segment(
                                kind="nota_celula", text=ctext, anchor_text=clean_text(str(v)) if v is not None else "",
                                author=(cell.comment.author or "").strip(), author_role="autor_comentario",
                                sheet=ws.title, cell=cell.coordinate,
                                location=f"Nota na folha «{ws.title}», célula {cell.coordinate}"))
                    if v is None or not isinstance(v, str):
                        continue
                    text = clean_text(v)
                    if len(text) < 2:
                        continue
                    if cell.row == 1 or (cell.column not in header and len(text) < 60):
                        header.setdefault(cell.column, text)
                    count += 1
                    if count > max_cells:
                        partial = True
                        break
                    col_name = header.get(cell.column)
                    loc = f"Folha «{ws.title}», célula {cell.coordinate}"
                    if col_name and col_name != text:
                        loc += f" (coluna «{col_name}»)"
                    f = formulas.get((ws.title, cell.coordinate))
                    if f:
                        loc += f"; valor calculado pela fórmula {f}"
                    segments.append(Segment(kind="celula", text=text, sheet=ws.title, cell=cell.coordinate,
                                            location=loc, extra={"formula": f} if f else {}))
                if partial:
                    break
            for t in threaded.get(ws.title, []):
                if not t["text"]:
                    continue
                anchor = ws[t["ref"]].value if t["ref"] else None
                segments.append(Segment(
                    kind="resposta" if t["parent"] else "nota_celula", text=t["text"],
                    anchor_text=clean_text(str(anchor)) if anchor is not None else "",
                    author=t["author"], author_role="autor_comentario", date=opc.iso_date(t["date"]),
                    sheet=ws.title, cell=t["ref"], ref=t["id"], parent_ref=t["parent"],
                    location=f"Comentário na folha «{ws.title}», célula {t['ref']}"))
            if partial:
                notes.append(f"Limite de {max_cells} células atingido; o restante conteúdo não foi indexado.")
                break
    finally:
        wb.close()
    if formulas:
        notes.append(f"{len(formulas)} célula(s) com fórmula: indexado o valor calculado guardado no ficheiro; "
                     "a fórmula fica registada na localização.")
    return ExtractedDocument(
        title=props.get("title", ""), author=props.get("creator", ""),
        last_modified_by=props.get("lastModifiedBy", ""), company=props.get("Company", ""),
        subject=props.get("subject", ""), keywords=props.get("keywords", ""),
        created=opc.iso_date(props.get("created")), modified=opc.iso_date(props.get("modified")),
        segments=segments, notes=notes, partial=partial, extractor="openpyxl+xml")


def extract_xls(path: str, ctx=None) -> ExtractedDocument:
    import xlrd

    from .legacy import ole_metadata

    try:
        book = xlrd.open_workbook(path, formatting_info=True, on_demand=True)
    except Exception:  # noqa: BLE001
        try:
            book = xlrd.open_workbook(path, on_demand=True)
        except Exception as e:  # noqa: BLE001
            raise ExtractionError(f"Não foi possível abrir o livro Excel 97-2003: {e}") from e
    segments: list[Segment] = []
    max_cells = getattr(ctx, "max_cells_per_workbook", 300_000) if ctx else 300_000
    count = 0
    partial = False
    for sh in book.sheets():
        for r in range(sh.nrows):
            for c in range(sh.ncols):
                cell = sh.cell(r, c)
                if cell.ctype != xlrd.XL_CELL_TEXT:
                    continue
                text = clean_text(cell.value)
                if len(text) < 2:
                    continue
                count += 1
                if count > max_cells:
                    partial = True
                    break
                ref = f"{_col_letter(c)}{r + 1}"
                segments.append(Segment(kind="celula", text=text, sheet=sh.name, cell=ref,
                                        location=f"Folha «{sh.name}», célula {ref}"))
            if partial:
                break
        for (r, c), note in getattr(sh, "cell_note_map", {}).items():
            ref = f"{_col_letter(c)}{r + 1}"
            text = clean_text(note.text)
            if text:
                segments.append(Segment(kind="nota_celula", text=text, author=(note.author or "").strip(),
                                        author_role="autor_comentario", sheet=sh.name, cell=ref,
                                        location=f"Nota na folha «{sh.name}», célula {ref}"))
    meta = ole_metadata(path)
    return ExtractedDocument(title=meta.get("title", ""), author=meta.get("author", ""),
                             last_modified_by=meta.get("last_saved_by", ""), company=meta.get("company", ""),
                             subject=meta.get("subject", ""), created=meta.get("created", ""),
                             modified=meta.get("modified", ""), segments=segments, partial=partial,
                             notes=["Limite de células atingido."] if partial else [], extractor="xlrd")

