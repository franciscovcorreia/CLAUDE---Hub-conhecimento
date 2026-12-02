"""Pesquisa local (SQLite FTS5) com sinónimos, radicais PT/EN e filtros combinados.

Sintaxe aceite na caixa de pesquisa:
  palavras soltas          todas têm de ocorrer (E)
  "expressão exata"        frase
  OU / OR                  alternativa entre os termos vizinhos
  -palavra                 excluir
  termo*                   prefixo

Cada palavra é procurada na forma original (sem acentos nem maiúsculas) e
pelos radicais em português e inglês. As expressões da taxonomia são
expandidas automaticamente para os conceitos equivalentes (por exemplo,
"centros de dados" também encontra "data centres").
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field

from ..core.authors import STATUS_LABELS
from ..core.classify import DOC_KIND_LABELS
from ..core.models import FAMILY_LABELS, KIND_LABELS, ROLE_LABELS
from ..core.taxonomy import Taxonomy
from ..core.text import STOPWORDS, WORD_RE, fold, stems_for
from ..indexing.analysis import relevance_level


@dataclass
class SearchQuery:
    text: str = ""
    themes: list[str] = field(default_factory=list)
    authors: list[str] = field(default_factory=list)
    date_from: str = ""
    date_to: str = ""
    families: list[str] = field(default_factory=list)
    kinds: list[str] = field(default_factory=list)
    folder_ids: list[int] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)
    min_relevance: int = 0
    document: str = ""          # parte do nome do ficheiro ou do título
    sort: str = "relevancia"    # relevancia | data_recente | data_antiga
    include_hidden: bool = False
    group_duplicates: bool = True
    limit: int = 200


@dataclass
class SearchResult:
    segment_id: int
    document_id: int
    score: float
    quote: str
    snippet: str
    anchor_text: str
    kind: str
    kind_label: str
    author_display: str
    author_role: str
    author_role_label: str
    author_status: str
    author_method: str
    author_raw: str
    visibility: str
    comment_date: str
    doc_created: str
    doc_modified: str
    file_mtime: str
    title: str
    filename: str
    paths: list[str]
    attachment_of: str
    location: str
    page: int | None
    page_approx: bool
    section: str
    slide: int | None
    sheet: str
    cell: str
    family: str
    family_label: str
    labels: list[str]
    classification: str
    class_confidence: str
    is_institutional: bool
    themes: list[tuple[str, str, list[str]]]
    entities: list[str]
    relevance: int
    relevance_label: str
    justification: list[str]
    matched_terms: list[str]
    duplicates: int = 0
    duplicate_paths: list[str] = field(default_factory=list)
    extra: dict = field(default_factory=dict)


class QueryParseError(ValueError):
    pass


def _quote(s: str) -> str:
    return '"' + s.replace('"', '""') + '"'


def _word_expr(word: str) -> tuple[str, list[str]]:
    prefix = word.endswith("*")
    w = word.rstrip("*")
    toks = WORD_RE.findall(fold(w))
    if not toks:
        return "", []
    if prefix:
        return " ".join(_quote(t) + "*" for t in toks), toks
    if len(toks) > 1:
        return _quote(" ".join(toks)), toks
    t = toks[0]
    alts = [_quote(t)]
    if len(t) >= 3 and not t.isdigit():
        for st in stems_for(t.casefold()):
            alts.append(f"stems : {_quote(st)}")
    return "(" + " OR ".join(dict.fromkeys(alts)) + ")", toks


def _phrase_expr(variants: list[str]) -> tuple[str, list[str]]:
    alts = []
    terms = []
    for v in variants:
        toks = WORD_RE.findall(fold(v))
        if toks:
            alts.append(_quote(" ".join(toks)))
            terms.append(v)
    return "(" + " OR ".join(dict.fromkeys(alts)) + ")", terms


def _is_stop(word: str, all_words: list[str]) -> bool:
    """Palavras vazias (de, the, ...) são ignoradas fora de aspas, salvo se forem toda a pesquisa."""
    return fold(word) in STOPWORDS and any(fold(w) not in STOPWORDS for w in all_words)


def build_match(text: str, taxonomy: Taxonomy | None) -> tuple[str, list[str]]:
    """Converte a pesquisa do utilizador numa expressão FTS5 segura."""
    tokens: list[tuple[str, str]] = []  # (tipo, valor)
    for m in re.finditer(r'(-?)"([^"]+)"|(\S+)', text):
        if m.group(2) is not None:
            tokens.append(("neg_phrase" if m.group(1) else "phrase", m.group(2)))
        else:
            tok = m.group(3)
            if tok.upper() in ("OU", "OR"):
                tokens.append(("or", tok))
            elif tok.startswith("-") and len(tok) > 1:
                tokens.append(("neg", tok[1:]))
            else:
                tokens.append(("word", tok))
    # agrupar palavras contíguas para detetar expressões da taxonomia
    parts: list[str] = []
    negs: list[str] = []
    terms: list[str] = []
    i = 0
    while i < len(tokens):
        kind, val = tokens[i]
        if kind == "word":
            j = i
            words = []
            while j < len(tokens) and tokens[j][0] == "word":
                words.append(tokens[j][1])
                j += 1
            run = " ".join(words)
            pos = 0
            concepts = taxonomy.find_concepts_in_query(run) if taxonomy else []
            for (a, b, variants) in concepts:
                for w in [x for x in run[pos:a].split() if not _is_stop(x, words)]:
                    e, t = _word_expr(w)
                    if e:
                        parts.append(e)
                        terms.extend(t)
                e, t = _phrase_expr(variants)
                if e:
                    parts.append(e)
                    terms.extend(t)
                pos = b
            for w in [x for x in run[pos:].split() if not _is_stop(x, words)]:
                e, t = _word_expr(w)
                if e:
                    parts.append(e)
                    terms.extend(t)
            i = j
            continue
        if kind == "phrase":
            toks = WORD_RE.findall(fold(val))
            if toks:
                parts.append(_quote(" ".join(toks)))
                terms.append(val)
        elif kind in ("neg", "neg_phrase"):
            toks = WORD_RE.findall(fold(val))
            if toks:
                negs.append(_quote(" ".join(toks)))
        elif kind == "or" and parts:
            parts.append("OR")
        i += 1
    while parts and parts[-1] == "OR":
        parts.pop()
    while parts and parts[0] == "OR":
        parts.pop(0)
    if not parts:
        if negs:
            raise QueryParseError("Indique pelo menos um termo a procurar além das exclusões.")
        return "", []
    # o FTS5 exige AND explícito entre grupos entre parênteses
    out: list[str] = []
    for p in parts:
        if out and p != "OR" and out[-1] != "OR":
            out.append("AND")
        out.append(p)
    expr = " ".join(out)
    for n in negs:
        expr = f"({expr}) NOT {n}"
    return expr, terms


class SearchEngine:
    def __init__(self, conn: sqlite3.Connection, taxonomy: Taxonomy | None = None,
                 authors: dict[str, dict] | None = None):
        self.conn = conn
        self.taxonomy = taxonomy
        self.authors = authors or {}

    # ------------------------------------------------------------------
    def search(self, q: SearchQuery) -> list[SearchResult]:
        match, terms = build_match(q.text, self.taxonomy) if q.text.strip() else ("", [])
        where: list[str] = []
        params: list = []
        if not q.include_hidden:
            where.append("s.visibility IN ('autorizado','institucional')")
        if q.themes:
            where.append(f"s.id IN (SELECT segment_id FROM segment_themes WHERE theme_id IN ({_ph(q.themes)}))")
            params += q.themes
        if q.authors:
            where.append(f"s.author_id IN ({_ph(q.authors)})")
            params += q.authors
        if q.date_from:
            where.append("COALESCE(NULLIF(s.date,''), NULLIF(d.created_at,''), d.modified_at) >= ?")
            params.append(q.date_from)
        if q.date_to:
            where.append("substr(COALESCE(NULLIF(s.date,''), NULLIF(d.created_at,''), d.modified_at),1,10) <= ?")
            params.append(q.date_to[:10])
        if q.families:
            where.append(f"d.family IN ({_ph(q.families)})")
            params += q.families
        if q.kinds:
            where.append(f"s.kind IN ({_ph(q.kinds)})")
            params += q.kinds
        if q.folder_ids:
            where.append(f"COALESCE(d.parent_id, d.id) IN (SELECT f.document_id FROM files f JOIN file_folders ff "
                         f"ON ff.file_id=f.id WHERE ff.folder_id IN ({_ph(q.folder_ids)}))")
            params += q.folder_ids
        if q.entities:
            where.append(f"s.id IN (SELECT segment_id FROM segment_entities WHERE entity IN ({_ph(q.entities)}))")
            params += q.entities
        if q.labels:
            where.append(f"d.id IN (SELECT document_id FROM document_labels WHERE label IN ({_ph(q.labels)}))")
            params += q.labels
        if q.document.strip():
            where.append("(d.title LIKE ? OR d.attachment_name LIKE ? OR COALESCE(d.parent_id, d.id) IN "
                         "(SELECT document_id FROM files WHERE name LIKE ? OR path LIKE ?))")
            like = f"%{q.document.strip()}%"
            params += [like, like, like, like]
        if q.min_relevance:
            where.append("s.relevance >= ?")
            params.append(q.min_relevance)
        fetch = q.limit * 4
        if match:
            sql = (
                "SELECT s.*, d.title, d.family, d.labels, d.doc_kind, d.class_confidence, d.is_institutional, "
                "d.created_at AS doc_created, d.modified_at AS doc_modified, d.parent_id AS doc_parent_id, d.attachment_name, "
                "d.meta_author, d.ext, "
                "bm25(segments_fts, 1.0, 0.6, 0.4, 0.35) AS rank, "
                "snippet(segments_fts, 0, '«', '»', ' … ', 30) AS snip "
                "FROM segments_fts JOIN segments s ON s.id = segments_fts.rowid "
                "JOIN documents d ON d.id = s.document_id "
                "WHERE segments_fts MATCH ? " + "".join(" AND " + w for w in where) +
                " ORDER BY rank LIMIT ?")
            try:
                rows = self.conn.execute(sql, [match] + params + [fetch]).fetchall()
            except sqlite3.OperationalError as e:
                raise QueryParseError(f"Pesquisa inválida: {e}") from e
        else:
            sql = (
                "SELECT s.*, d.title, d.family, d.labels, d.doc_kind, d.class_confidence, d.is_institutional, "
                "d.created_at AS doc_created, d.modified_at AS doc_modified, d.parent_id AS doc_parent_id, d.attachment_name, "
                "d.meta_author, d.ext, 0.0 AS rank, NULL AS snip "
                "FROM segments s JOIN documents d ON d.id = s.document_id " +
                ("WHERE " + " AND ".join(where) if where else "") +
                " ORDER BY s.relevance DESC, COALESCE(NULLIF(s.date,''), d.modified_at) DESC LIMIT ?")
            rows = self.conn.execute(sql, params + [fetch]).fetchall()
        return self._build(rows, terms, q)

    # ------------------------------------------------------------------
    def _build(self, rows, terms: list[str], q: SearchQuery) -> list[SearchResult]:
        if not rows:
            return []
        seg_ids = [r["id"] for r in rows]
        doc_ids = {r["document_id"] for r in rows} | {r["doc_parent_id"] for r in rows if r["doc_parent_id"]}
        themes = defaultdict(list)
        for t in _chunked(self.conn, "SELECT segment_id, theme_id, terms FROM segment_themes WHERE segment_id IN ({})", seg_ids):
            label = self.taxonomy.label(t["theme_id"]) if self.taxonomy else t["theme_id"]
            themes[t["segment_id"]].append((t["theme_id"], label, json.loads(t["terms"] or "[]")))
        ents = defaultdict(list)
        for e in _chunked(self.conn, "SELECT segment_id, entity FROM segment_entities WHERE segment_id IN ({})", seg_ids):
            ents[e["segment_id"]].append(e["entity"])
        paths = defaultdict(list)
        for f in _chunked(self.conn, "SELECT document_id, path, name, mtime FROM files WHERE document_id IN ({})", list(doc_ids)):
            paths[f["document_id"]].append(f)
        folded_terms = [fold(t) for t in terms]
        results: list[SearchResult] = []
        for r in rows:
            score = -float(r["rank"] or 0.0)
            boost = 1.0
            if r["author_status"] == "autorizado":
                boost += 0.3
            if r["visibility"] == "institucional":
                boost += 0.25
            if r["kind"] in ("comentario", "resposta", "insercao", "anotacao_pdf", "nota_celula"):
                boost += 0.1
            boost += (r["relevance"] or 0) / 200
            score = score * boost if score > 0 else (r["relevance"] or 0) / 100
            doc_key = r["doc_parent_id"] or r["document_id"]
            frows = paths.get(doc_key, [])
            file_paths = [f["path"] for f in frows]
            mtime = ""
            if frows and frows[0]["mtime"]:
                from datetime import datetime
                mtime = datetime.fromtimestamp(frows[0]["mtime"]).isoformat(timespec="seconds")
            filename = r["attachment_name"] or (frows[0]["name"] if frows else "")
            labels = json.loads(r["labels"] or "[]")
            vis = r["visibility"]
            if vis == "institucional" and r["author_status"] != "autorizado":
                author_display = "Autoria individual não identificada"
            elif r["author_status"] == "autorizado":
                a = self.authors.get(r["author_id"] or "", {})
                author_display = a.get("name") or r["author_raw"] or ""
            elif r["author_status"] == "nao_autorizado":
                author_display = f"{r['author_raw']} (não autorizado)" if q.include_hidden else "Autor não autorizado"
            else:
                author_display = "Autoria desconhecida"
            ftext = fold(r["text"] + " " + (r["anchor_text"] or ""))
            matched = [t for t, ft in zip(terms, folded_terms) if ft and ft in ftext]
            classification = " / ".join(labels)
            if r["doc_kind"]:
                classification = (classification + " · " if classification else "") + DOC_KIND_LABELS.get(r["doc_kind"], r["doc_kind"])
            seg_themes = themes.get(r["id"], [])
            just = self._justify(r, matched, seg_themes, labels, classification, author_display)
            extra = json.loads(r["extra"]) if r["extra"] else {}
            results.append(SearchResult(
                segment_id=r["id"], document_id=r["document_id"], score=round(score, 4), quote=r["text"],
                snippet=r["snip"] or r["text"][:300], anchor_text=r["anchor_text"] or "", kind=r["kind"],
                kind_label=KIND_LABELS.get(r["kind"], r["kind"]), author_display=author_display,
                author_role=r["author_role"] or "", author_role_label=ROLE_LABELS.get(r["author_role"] or "", ""),
                author_status=r["author_status"] or "", author_method=r["author_method"] or "",
                author_raw=r["author_raw"] or "", visibility=vis, comment_date=r["date"] or "",
                doc_created=r["doc_created"] or "", doc_modified=r["doc_modified"] or "", file_mtime=mtime,
                title=r["title"] or "", filename=filename, paths=file_paths,
                attachment_of=(frows[0]["path"] if r["attachment_name"] and frows else ""),
                location=r["location"] or "", page=r["page"], page_approx=bool(r["page_approx"]),
                section=r["heading"] or "", slide=r["slide"], sheet=r["sheet"] or "", cell=r["cell"] or "",
                family=r["family"] or "", family_label=FAMILY_LABELS.get(r["family"] or "", r["family"] or ""),
                labels=labels, classification=classification, class_confidence=r["class_confidence"] or "",
                is_institutional=bool(r["is_institutional"]), themes=seg_themes, entities=ents.get(r["id"], []),
                relevance=r["relevance"] or 0, relevance_label=relevance_level(r["relevance"] or 0),
                justification=just, matched_terms=matched, extra=extra))
        if q.sort == "data_recente":
            results.sort(key=lambda x: (x.comment_date or x.doc_created or x.doc_modified or ""), reverse=True)
        elif q.sort == "data_antiga":
            results.sort(key=lambda x: (x.comment_date or x.doc_created or x.doc_modified or "9999"))
        else:
            results.sort(key=lambda x: -x.score)
        if q.group_duplicates:
            results = _group(results, rows)
        return results[:q.limit]

    def _justify(self, r, matched, seg_themes, labels, classification, author_display) -> list[str]:
        out = []
        if matched:
            out.append("Corresponde aos termos: " + ", ".join(f"«{m}»" for m in matched[:8]))
        elif r["snip"]:
            out.append("Corresponde à pesquisa (forma flexionada, radical ou sinónimo).")
        for _tid, label, tterms in seg_themes[:4]:
            out.append(f"Tema «{label}» (termos encontrados: {', '.join(tterms[:4])})")
        if r["author_status"] == "autorizado":
            out.append(f"Autor autorizado: {author_display} ({r['author_method']}; "
                       f"{ROLE_LABELS.get(r['author_role'] or '', '').lower()})")
        if r["visibility"] == "institucional":
            out.append(f"Documento identificado como contributo institucional ({classification}; "
                       f"confiança {r['class_confidence']}). A autoria individual não está identificada.")
        elif classification:
            out.append(f"Classificação documental: {classification}")
        out.append(f"Relevância temática {relevance_level(r['relevance'] or 0)} ({r['relevance']}/100)")
        return out

    # ------------------------------------------------------------------
    def context(self, segment_id: int, radius: int = 2) -> list[sqlite3.Row]:
        r = self.conn.execute("SELECT document_id, ordinal, kind FROM segments WHERE id=?", (segment_id,)).fetchone()
        if r is None:
            return []
        return self.conn.execute(
            "SELECT id, kind, text, location, author_raw, visibility FROM segments WHERE document_id=? "
            "AND ordinal BETWEEN ? AND ? AND kind IN ('corpo','titulo','tabela','diapositivo','celula','email_corpo','pagina_ocr') "
            "ORDER BY ordinal", (r["document_id"], r["ordinal"] - radius, r["ordinal"] + radius)).fetchall()

    def thread_messages(self, document_id: int) -> list[sqlite3.Row]:
        """Outras mensagens de correio da mesma conversa (Message-ID, In-Reply-To, References ou assunto)."""
        r = self.conn.execute("SELECT thread_key FROM documents WHERE id=?", (document_id,)).fetchone()
        if r is None or not r["thread_key"]:
            return []
        return self.conn.execute(
            "SELECT d.id, d.title, d.created_at, d.meta_author, d.author_status, "
            "(SELECT path FROM files f WHERE f.document_id=d.id LIMIT 1) AS path FROM documents d "
            "WHERE d.thread_key=? ORDER BY d.created_at", (r["thread_key"],)).fetchall()

    def thread(self, segment_id: int) -> list[sqlite3.Row]:
        """Comentário de origem e respostas associadas."""
        r = self.conn.execute("SELECT id, parent_id, document_id FROM segments WHERE id=?", (segment_id,)).fetchone()
        if r is None:
            return []
        root = r["parent_id"] or r["id"]
        return self.conn.execute(
            "SELECT id, kind, text, author_raw, author_status, visibility, date FROM segments "
            "WHERE (id=? OR parent_id=?) AND document_id=? ORDER BY date, id", (root, root, r["document_id"])).fetchall()


def _ph(items) -> str:
    return ",".join("?" * len(items))


def _chunked(conn, sql: str, ids: list, size: int = 900):
    for i in range(0, len(ids), size):
        part = ids[i:i + size]
        yield from conn.execute(sql.format(_ph(part)), part)


def _group(results: list[SearchResult], rows) -> list[SearchResult]:
    """Agrupa citações idênticas (por exemplo, o mesmo comentário em várias versões de um documento)."""
    hashes = {r["id"]: r["text_hash"] for r in rows}
    seen: dict[tuple, SearchResult] = {}
    out = []
    for res in results:
        key = (hashes.get(res.segment_id), res.kind, res.author_raw)
        if key in seen:
            first = seen[key]
            first.duplicates += 1
            for p in res.paths:
                if p not in first.paths and p not in first.duplicate_paths:
                    first.duplicate_paths.append(p)
            continue
        seen[key] = res
        out.append(res)
    return out


def facet_values(conn: sqlite3.Connection) -> dict[str, list[tuple[str, int]]]:
    """Valores disponíveis para os filtros, com contagens."""
    out = {}
    out["entities"] = [(r[0], r[1]) for r in conn.execute(
        "SELECT entity, COUNT(*) FROM segment_entities GROUP BY entity ORDER BY COUNT(*) DESC LIMIT 200")]
    out["labels"] = [(r[0], r[1]) for r in conn.execute(
        "SELECT label, COUNT(*) FROM document_labels GROUP BY label ORDER BY label")]
    out["families"] = [(r[0], r[1]) for r in conn.execute(
        "SELECT family, COUNT(*) FROM documents GROUP BY family ORDER BY family")]
    out["kinds"] = [(r[0], r[1]) for r in conn.execute(
        "SELECT kind, COUNT(*) FROM segments GROUP BY kind ORDER BY kind")]
    out["themes"] = [(r[0], r[1]) for r in conn.execute(
        "SELECT theme_id, COUNT(*) FROM segment_themes st JOIN segments s ON s.id=st.segment_id "
        "WHERE s.visibility!='oculto' GROUP BY theme_id ORDER BY COUNT(*) DESC")]
    return out


__all__ = ["SearchEngine", "SearchQuery", "SearchResult", "QueryParseError", "build_match", "facet_values",
           "STATUS_LABELS"]
