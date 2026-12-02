"""Extração de documentos Word (DOCX/DOCM) por leitura direta do XML interno.

Extrai: texto por parágrafo (com secção e página aproximada), tabelas,
comentários (autor, iniciais, data, texto comentado, respostas), controlo de
alterações (inserções, eliminações e movimentos, com autor e data),
cabeçalhos, rodapés, notas de rodapé e metadados.

Nota sobre páginas: o DOCX não guarda paginação fixa. A página indicada vem
das quebras de página que o Word registou na última gravação
(w:lastRenderedPageBreak) e é sempre apresentada como aproximada.
"""
from __future__ import annotations

from ..core.models import ExtractedDocument, Segment
from ..core.text import clean_text
from . import opc
from .opc import attr, localname

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

_CONTAINERS = {"hyperlink", "smartTag", "customXml", "fldSimple", "sdt", "sdtContent",
               "ins", "del", "moveTo", "moveFrom", "dir", "bdo"}


def _styles(z, main: str) -> dict[str, tuple[str, int | None]]:
    out: dict[str, tuple[str, int | None]] = {}
    targets = opc.rel_targets(z, main, "/styles")
    root = opc.read_xml(z, targets[0]) if targets else opc.read_xml(z, "word/styles.xml")
    if root is None:
        return out
    for st in root:
        if localname(st) != "style":
            continue
        sid = attr(st, "styleId")
        name = ""
        level = None
        for ch in st:
            ln = localname(ch)
            if ln == "name":
                name = attr(ch, "val")
            elif ln == "pPr":
                for p in ch:
                    if localname(p) == "outlineLvl":
                        try:
                            level = int(attr(p, "val"))
                        except ValueError:
                            pass
        low = (name or sid).lower().replace(" ", "")
        for prefix in ("heading", "título", "titulo", "cabeçalho"):
            if low.startswith(prefix) and low[len(prefix):].isdigit():
                level = int(low[len(prefix):]) - 1
        if low in ("title", "título", "titulo"):
            level = -1
        out[sid] = (name, level)
    return out


class _Walker:
    def __init__(self, styles):
        self.styles = styles
        self.page = 1
        self.saw_page_info = False
        self.headings: list[tuple[int, str]] = []
        self.title_candidate = ""
        self.segments: list[Segment] = []
        self.anchors: dict[str, list[str]] = {}
        self.open_comments: set[str] = set()
        self.comment_pos: dict[str, tuple[int, str]] = {}
        self.cell: tuple[int, int, int] | None = None
        self.table_count = 0
        self._rev_stack: list[dict] = []
        self._para_count = 0

    @property
    def section(self) -> str:
        return " › ".join(h for _, h in self.headings)

    def walk(self, el):
        for ch in el:
            ln = localname(ch)
            if ln == "p":
                self.paragraph(ch)
            elif ln == "tbl":
                self.table(ch)
            elif ln in ("sdt", "sdtContent", "customXml", "smartTag"):
                self.walk(ch)
            elif ln in ("commentRangeStart", "commentRangeEnd"):  # marcadores entre parágrafos ou células
                self._inline([ch], [])
            elif ln == "AlternateContent":
                for alt in ch:
                    if localname(alt) == "Choice":
                        self.walk(alt)
                        break

    def table(self, tbl):
        self.table_count += 1
        tid = self.table_count
        saved = self.cell
        r = 0
        for tr in tbl:
            if localname(tr) != "tr":
                continue
            r += 1
            c = 0
            for tc in tr:
                if localname(tc) != "tc":
                    continue
                c += 1
                self.cell = (tid, r, c)
                self.walk(tc)
        self.cell = saved

    def _heading_level(self, p) -> int | None:
        level = None
        for ch in p:
            if localname(ch) == "pPr":
                for pp in ch:
                    ln = localname(pp)
                    if ln == "pStyle":
                        level = self.styles.get(attr(pp, "val"), ("", None))[1]
                    elif ln == "outlineLvl":
                        try:
                            lv = int(attr(pp, "val"))
                            if lv < 9:
                                level = lv
                        except ValueError:
                            pass
        return level

    def paragraph(self, p):
        self._para_count += 1
        start_page = self.page
        parts: list[str] = []
        self._inline(p, parts)
        for cid in self.open_comments:  # intervalo comentado que continua no parágrafo seguinte
            self.anchors.setdefault(cid, []).append("\n")
        text = clean_text("".join(parts))
        if not text:
            return
        level = self._heading_level(p)
        if level is not None and self.cell is None and len(text) < 300:
            if level < 0:
                self.title_candidate = self.title_candidate or text
                kind = "titulo"
            else:
                self.headings = [h for h in self.headings if h[0] < level] + [(level, text)]
                kind = "titulo"
        else:
            kind = "tabela" if self.cell else "corpo"
        loc = self._location(start_page)
        seg = Segment(kind=kind, text=text, heading=self.section, page=start_page if self.saw_page_info or start_page > 1 else None,
                      page_approx=True, location=loc)
        if self.cell:
            seg.extra["tabela"] = {"tabela": self.cell[0], "linha": self.cell[1], "coluna": self.cell[2]}
        self.segments.append(seg)

    def _location(self, page: int) -> str:
        parts = []
        if self.section:
            parts.append(f"Secção «{self.section}»")
        if self.cell:
            parts.append(f"Tabela {self.cell[0]}, linha {self.cell[1]}, coluna {self.cell[2]}")
        if self.saw_page_info or page > 1:
            parts.append(f"página ≈ {page}")
        return "; ".join(parts)

    def _emit_text(self, s: str, parts: list[str]):
        parts.append(s)
        for cid in self.open_comments:
            self.anchors.setdefault(cid, []).append(s)
        for rev in self._rev_stack:
            if rev["kind"] == "insercao":
                rev["text"].append(s)

    def _inline(self, el, parts: list[str]):
        for ch in el:
            ln = localname(ch)
            if ln == "r":
                self._run(ch, parts)
            elif ln in ("ins", "moveTo", "del", "moveFrom"):
                kind = "insercao" if ln in ("ins", "moveTo") else "eliminacao"
                rev = {"kind": kind, "author": attr(ch, "author"), "date": attr(ch, "date"),
                       "text": [], "page": self.page, "move": ln.startswith("move")}
                self._rev_stack.append(rev)
                self._inline(ch, parts)
                self._rev_stack.pop()
                self._store_rev(rev)
            elif ln == "commentRangeStart":
                cid = attr(ch, "id")
                self.open_comments.add(cid)
                self.comment_pos.setdefault(cid, (self.page, self.section))
            elif ln == "commentRangeEnd":
                self.open_comments.discard(attr(ch, "id"))
            elif ln in _CONTAINERS:
                self._inline(ch, parts)
            elif ln == "AlternateContent":
                for alt in ch:
                    if localname(alt) == "Choice":
                        self._inline(alt, parts)
                        break

    def _run(self, r, parts: list[str]):
        in_del = any(rv["kind"] == "eliminacao" for rv in self._rev_stack)
        for ch in r:
            ln = localname(ch)
            if ln == "t":
                if not in_del:
                    self._emit_text(ch.text or "", parts)
            elif ln == "delText":
                for rev in self._rev_stack:
                    if rev["kind"] == "eliminacao":
                        rev["text"].append(ch.text or "")
            elif ln in ("tab", "ptab"):
                if not in_del:
                    self._emit_text(" ", parts)
            elif ln in ("br", "cr"):
                if attr(ch, "type") == "page":
                    self.page += 1
                    self.saw_page_info = True
                if not in_del:
                    self._emit_text(" ", parts)
            elif ln == "lastRenderedPageBreak":
                self.page += 1
                self.saw_page_info = True
            elif ln == "noBreakHyphen":
                if not in_del:
                    self._emit_text("-", parts)
            elif ln == "commentReference":
                cid = attr(ch, "id")
                self.comment_pos.setdefault(cid, (self.page, self.section))

    def _store_rev(self, rev):
        text = clean_text("".join(rev["text"]))
        if not text:
            return
        kind = rev["kind"]
        if rev["move"] and kind == "eliminacao":
            # origem de um movimento: o mesmo texto é registado no destino (moveTo); não se duplica
            return
        label = "Texto movido" if rev["move"] else ("Texto acrescentado" if kind == "insercao" else "Texto eliminado")
        loc = self._location(rev["page"])
        self.segments.append(Segment(kind=kind, text=text, heading=self.section, author=rev["author"],
                                     author_role="autor_alteracao", date=opc.iso_date(rev["date"]),
                                     page=rev["page"] if self.saw_page_info or rev["page"] > 1 else None,
                                     page_approx=True,
                                     location=f"{label} (controlo de alterações)" + (f"; {loc}" if loc else ""),
                                     extra={"movimento": rev["move"]}))


def _comments(z, main: str) -> list[dict]:
    targets = opc.rel_targets(z, main, "/comments")
    root = opc.read_xml(z, targets[0]) if targets else None
    if root is None:
        return []
    out = []
    for c in root:
        if localname(c) != "comment":
            continue
        paras = [p for p in c.iter() if localname(p) == "p"]
        text = clean_text("\n".join(opc.all_text(p) for p in paras))
        para_ids = [attr(p, "paraId") for p in paras if attr(p, "paraId")]
        out.append({"id": attr(c, "id"), "author": attr(c, "author"), "initials": attr(c, "initials"),
                    "date": attr(c, "date"), "text": text, "para_ids": para_ids})
    # respostas e estado (Word 2013+)
    parent_of: dict[str, str] = {}
    done: dict[str, bool] = {}
    for t in opc.rel_targets(z, main, "/commentsExtended"):
        r = opc.read_xml(z, t)
        if r is None:
            continue
        for ex in r.iter():
            if localname(ex) == "commentEx":
                pid = attr(ex, "paraId")
                if attr(ex, "paraIdParent"):
                    parent_of[pid] = attr(ex, "paraIdParent")
                done[pid] = attr(ex, "done") == "1"
    # datas UTC (Word 365)
    durable: dict[str, str] = {}
    for t in opc.rel_targets(z, main, "/commentsIds"):
        r = opc.read_xml(z, t)
        if r is not None:
            for el in r.iter():
                if localname(el) == "commentId":
                    durable[attr(el, "paraId")] = attr(el, "durableId")
    utc: dict[str, str] = {}
    for t in opc.rel_targets(z, main, "/commentsExtensible"):
        r = opc.read_xml(z, t)
        if r is not None:
            for el in r.iter():
                if localname(el) == "commentExtensible" and attr(el, "dateUtc"):
                    utc[attr(el, "durableId")] = attr(el, "dateUtc")
    para_to_comment = {}
    for c in out:
        for pid in c["para_ids"]:
            para_to_comment[pid] = c["id"]
    for c in out:
        last = c["para_ids"][-1] if c["para_ids"] else ""
        c["parent"] = para_to_comment.get(parent_of.get(last, ""), "")
        if c["parent"] == c["id"]:
            c["parent"] = ""
        c["done"] = done.get(last, False)
        d = durable.get(last)
        c["date_utc"] = utc.get(d, "") if d else ""
    # estrutura da conversa: raiz e nível (respostas a respostas), com proteção contra ciclos
    by_id = {c["id"]: c for c in out}
    for c in out:
        seen, cur, depth = {c["id"]}, c, 0
        while cur["parent"] and cur["parent"] in by_id and cur["parent"] not in seen:
            seen.add(cur["parent"])
            cur = by_id[cur["parent"]]
            depth += 1
        c["root"], c["depth"] = cur["id"], depth
    return out


def _part_text(z, part: str) -> list[str]:
    root = opc.read_xml(z, part)
    if root is None:
        return []
    return [t for t in (clean_text(opc.all_text(p)) for p in root.iter() if localname(p) == "p") if t]


def _notes(z, main: str, rel: str, item: str) -> list[tuple[str, str]]:
    out = []
    for t in opc.rel_targets(z, main, rel):
        root = opc.read_xml(z, t)
        if root is None:
            continue
        for fn in root:
            if localname(fn) != item or attr(fn, "type") in ("separator", "continuationSeparator", "continuationNotice"):
                continue
            text = clean_text(" ".join(opc.all_text(p) for p in fn.iter() if localname(p) == "p"))
            if text:
                out.append((attr(fn, "id"), text))
    return out


def extract(path: str, ctx=None) -> ExtractedDocument:
    with opc.open_zip(path) as z:
        main = opc.main_part(z, "word/document.xml")
        root = opc.read_xml(z, main)
        if root is None:
            from ..core.models import ExtractionError
            raise ExtractionError("Não foi possível ler o conteúdo principal do documento Word.")
        props = opc.core_properties(z)
        body = next((el for el in root if localname(el) == "body"), root)
        walker = _Walker(_styles(z, main))
        walker.walk(body)
        segments = walker.segments

        # comentários
        comments = _comments(z, main)
        id_to_ref = {c["id"]: f"c{c['id']}" for c in comments}
        for c in comments:
            if not c["text"]:
                continue
            page, section = walker.comment_pos.get(c["id"], (None, ""))
            raw = clean_text("".join(walker.anchors.get(c["id"], [])))
            if not raw and c["root"] != c["id"]:  # resposta sem intervalo próprio: herda o da conversa
                raw = clean_text("".join(walker.anchors.get(c["root"], [])))
            anchor = "\n".join(ln for ln in raw.split("\n") if ln)
            is_reply = bool(c["parent"])
            if not walker.comment_pos.get(c["id"]) and c["root"] in walker.comment_pos:
                walker.comment_pos[c["id"]] = walker.comment_pos[c["root"]]
            loc = []
            loc.append(("Resposta a comentário Word" + (f" (nível {c['depth']} da conversa)" if c["depth"] > 1 else ""))
                       if is_reply else "Comentário Word")
            if section:
                loc.append(f"associado à secção «{section}»")
            if page and walker.saw_page_info:
                loc.append(f"página ≈ {page}")
            date = opc.iso_date(c["date_utc"]) if c["date_utc"] else opc.iso_date(c["date"])
            segments.append(Segment(
                kind="resposta" if is_reply else "comentario", text=c["text"], anchor_text=anchor,
                heading=section, author=c["author"], author_role="autor_comentario", date=date,
                page=page if walker.saw_page_info else None, page_approx=True,
                location="; ".join(loc), ref=id_to_ref[c["id"]],
                parent_ref=id_to_ref.get(c["parent"], ""),
                extra={"iniciais": c["initials"], "resolvido": c["done"], "conversa": id_to_ref[c["root"]],
                       "nivel": c["depth"], "paragrafos_ancora": anchor.count("\n") + 1 if anchor else 0,
                       "data_fonte": "UTC (commentsExtensible)" if c["date_utc"] else "data registada pelo Word (fuso horário não garantido)"}))

        # cabeçalhos e rodapés
        header_lines: list[str] = []
        for rel in ("/header", "/footer"):
            for t in opc.rel_targets(z, main, rel):
                for line in _part_text(z, t):
                    if line not in header_lines:
                        header_lines.append(line)
        for line in header_lines:
            segments.append(Segment(kind="cabecalho", text=line, location="Cabeçalho ou rodapé"))
        for nid, text in _notes(z, main, "/footnotes", "footnote"):
            segments.append(Segment(kind="nota_rodape", text=text, location=f"Nota de rodapé {nid}"))
        for nid, text in _notes(z, main, "/endnotes", "endnote"):
            segments.append(Segment(kind="nota_rodape", text=text, location=f"Nota final {nid}"))

        notes = []
        if not walker.saw_page_info:
            notes.append("O ficheiro não tem paginação registada; as páginas não são indicadas.")
        pages = props.get("Pages")
        return ExtractedDocument(
            title=props.get("title") or walker.title_candidate,
            author=props.get("creator", ""),
            last_modified_by=props.get("lastModifiedBy", ""),
            company=props.get("Company", ""),
            subject=props.get("subject", ""),
            keywords=props.get("keywords", ""),
            created=opc.iso_date(props.get("created")),
            modified=opc.iso_date(props.get("modified")),
            page_count=int(pages) if pages and pages.isdigit() else None,
            header_text="\n".join(header_lines),
            segments=segments,
            notes=notes,
            extractor="docx-xml",
        )
