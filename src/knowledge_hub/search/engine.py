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
    expand: str = "auto"        # auto (só se os resultados diretos forem insuficientes) | nunca | sempre
    min_documents: int = 5      # abaixo deste número de documentos diretos, a pesquisa é alargada
    audit: bool = True          # registar a estratégia de pesquisa (auditoria local)
    provenances: list[str] = field(default_factory=list)  # proveniência do documento (ver indexing.analysis)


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
    origin: str = "direto"          # direto | proximidade | relacao
    expansion_reason: str = ""
    categories: list[str] = field(default_factory=list)
    author_kind: str = ""
    provenance: str = ""


@dataclass
class QueryGroup:
    """Um elemento da pesquisa: palavra, frase ou conceito da taxonomia."""
    raw: str
    expr: str
    terms: list[str]
    concept: list[str] = field(default_factory=list)
    themes: list[str] = field(default_factory=list)
    broad: bool = False


@dataclass
class DocumentHit:
    document_id: int
    score: float
    title: str
    filename: str
    paths: list[str]
    family_label: str
    classification: str
    class_confidence: str
    categories: list[str]
    explanation: str
    is_institutional: bool
    sections: list[str]
    segments: list[SearchResult]
    groups_matched: list[str]
    origin: str = "direto"
    reasons: list[str] = field(default_factory=list)
    provenance: str = ""
    date: str = ""
    authors: list[str] = field(default_factory=list)

    @property
    def best(self) -> SearchResult:
        return self.segments[0]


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


def parse_groups(text: str, taxonomy: Taxonomy | None) -> tuple[list[QueryGroup], list[str], bool]:
    """Divide a pesquisa em grupos (conceitos, frases e palavras). Devolve (grupos, exclusões, tem OU)."""
    groups: list[QueryGroup] = []
    negs: list[str] = []
    has_or = False
    words_run: list[str] = []

    def flush():
        if not words_run:
            return
        run = " ".join(words_run)
        pos = 0
        concepts = taxonomy.find_concepts_in_query(run) if taxonomy else []
        all_words = run.split()
        for (a, b, variants) in concepts:
            for w in [x for x in run[pos:a].split() if not _is_stop(x, all_words)]:
                e, t = _word_expr(w)
                if e:
                    groups.append(QueryGroup(w, e, t))
            e, t = _phrase_expr(variants)
            if e:
                groups.append(QueryGroup(run[a:b], e, t, concept=list(variants),
                                         themes=taxonomy.themes_of(run[a:b]) if taxonomy else [],
                                         broad=taxonomy.is_broad(run[a:b]) if taxonomy else False))
            pos = b
        for w in [x for x in run[pos:].split() if not _is_stop(x, all_words)]:
            e, t = _word_expr(w)
            if e:
                groups.append(QueryGroup(w, e, t))
        words_run.clear()

    for m in re.finditer(r'(-?)"([^"]+)"|(\S+)', text):
        if m.group(2) is not None:
            flush()
            toks = WORD_RE.findall(fold(m.group(2)))
            if toks and m.group(1):
                negs.append(_quote(" ".join(toks)))
            elif toks:
                groups.append(QueryGroup(m.group(2), _quote(" ".join(toks)), [m.group(2)]))
        else:
            tok = m.group(3)
            if tok.upper() in ("OU", "OR"):
                has_or = True
                flush()
            elif tok.startswith("-") and len(tok) > 1:
                flush()
                toks = WORD_RE.findall(fold(tok[1:]))
                if toks:
                    negs.append(_quote(" ".join(toks)))
            else:
                words_run.append(tok)
    flush()
    return groups, negs, has_or


def _combine(exprs: list[str], negs: list[str]) -> str:
    expr = " AND ".join(f"({e})" for e in exprs)
    for n in negs:
        expr = f"({expr}) NOT {n}"
    return expr


class SearchEngine:
    def __init__(self, conn: sqlite3.Connection, taxonomy: Taxonomy | None = None,
                 authors: dict[str, dict] | None = None, record_history: bool = False):
        self.conn = conn
        self.record_history = record_history  # D4: desligado por defeito
        self.taxonomy = taxonomy
        self.authors = authors or {}

    # ------------------------------------------------------------------
    def _filters(self, q: SearchQuery) -> tuple[list[str], list]:
        where: list[str] = []
        params: list = []
        if not q.include_hidden:
            where.append("s.visibility IN ('autorizado','institucional')")
        if q.themes:
            themes = list(dict.fromkeys(d for t in q.themes for d in (self.taxonomy.descendants(t)
                                                                      if self.taxonomy else [t])))
            where.append(f"s.id IN (SELECT segment_id FROM segment_themes WHERE theme_id IN ({_ph(themes)}))")
            params += themes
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
        if q.provenances:
            where.append(f"COALESCE(d.provenance, '') IN ({_ph(q.provenances)})")
            params += q.provenances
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
        return where, params

    _SELECT = ("SELECT s.*, d.title, d.family, d.labels, d.doc_kind, d.class_confidence, d.is_institutional, "
               "d.created_at AS doc_created, d.modified_at AS doc_modified, d.parent_id AS doc_parent_id, "
               "d.attachment_name, d.meta_author, d.ext, d.class_categories, d.provenance, ")

    def _match_rows(self, match: str, where, params, fetch: int):
        sql = (self._SELECT + "bm25(segments_fts, 1.0, 0.6, 0.4, 0.35) AS rank, "
               "snippet(segments_fts, 0, '«', '»', ' … ', 30) AS snip "
               "FROM segments_fts JOIN segments s ON s.id = segments_fts.rowid "
               "JOIN documents d ON d.id = s.document_id "
               "WHERE segments_fts MATCH ? " + "".join(" AND " + w for w in where) + " ORDER BY rank LIMIT ?")
        try:
            return self.conn.execute(sql, [match] + params + [fetch]).fetchall()
        except sqlite3.OperationalError as e:
            raise QueryParseError(f"Pesquisa inválida: {e}") from e

    def search(self, q: SearchQuery) -> list[SearchResult]:
        match, terms = build_match(q.text, self.taxonomy) if q.text.strip() else ("", [])
        where, params = self._filters(q)
        fetch = q.limit * 4
        if not match:
            sql = (self._SELECT + "0.0 AS rank, NULL AS snip "
                   "FROM segments s JOIN documents d ON d.id = s.document_id " +
                   ("WHERE " + " AND ".join(where) if where else "") +
                   " ORDER BY s.relevance DESC, COALESCE(NULLIF(s.date,''), d.modified_at) DESC LIMIT ?")
            rows = self.conn.execute(sql, params + [fetch]).fetchall()
            return self._build(rows, terms, q)
        groups, negs, has_or = parse_groups(q.text, self.taxonomy)
        results = self._build(self._match_rows(match, where, params, fetch), terms, q, groups=groups)
        strategy = [{"nivel": "direto", "expressao": match, "documentos": len({r.document_id for r in results})}]
        expanded: list[SearchResult] = []
        explicit_phrase = '"' in q.text
        if q.expand != "nunca" and not has_or and not explicit_phrase and any(g.concept for g in groups):
            n_docs = len({r.document_id for r in results})
            broad = any(g.broad for g in groups)
            # Sem resultados diretos: alargar todos os conceitos. Com poucos: só os conceitos principais de tema.
            if q.expand == "sempre" or n_docs == 0 or (n_docs < q.min_documents and broad):
                seen = {r.segment_id for r in results}
                lvl1 = self._expand(q, groups, negs, where, params, "proximidade", seen,
                                    only_broad=n_docs > 0 and q.expand != "sempre")
                expanded += lvl1
                strategy.append({"nivel": "proximidade", "termos": self._last_expansion_terms,
                                 "documentos": len({r.document_id for r in lvl1})})
                if q.expand == "sempre" or (n_docs == 0 and not lvl1):
                    lvl2 = self._expand(q, groups, negs, where, params, "relacao", seen)
                    expanded += lvl2
                    strategy.append({"nivel": "relacao", "termos": self._last_expansion_terms,
                                     "documentos": len({r.document_id for r in lvl2})})
        if q.audit and self.record_history:
            self._audit(q, strategy, len(results), len(expanded))
        self.last_strategy = strategy
        return (results + expanded)[:q.limit]

    def _expand(self, q, groups, negs, where, params, level: str, seen: set,
                only_broad: bool = False) -> list[SearchResult]:
        """Pesquisa complementar: substitui cada conceito pelos conceitos próximos (ou relacionados)."""
        exprs, reasons = [], {}
        self._last_expansion_terms = []
        for g in groups:
            if not g.concept or (only_broad and not g.broad):
                exprs.append(g.expr)
                continue
            concepts = (self.taxonomy.proximity_concepts(g.themes, g.concept) if level == "proximidade"
                        else self.taxonomy.related_concepts(g.themes, g.concept))
            terms = []
            for tid, c in concepts:
                for v in c:
                    # termos demasiado genéricos (siglas de 2 letras) não alargam a pesquisa no nível «relação»
                    if level == "relacao" and len(v) < 4:
                        continue
                    terms.append(v)
                    reasons[fold(v)] = (v, g.raw, self.taxonomy.label(tid))
            if not terms:
                return []
            e, _t = _phrase_expr(terms)
            exprs.append(e)
            self._last_expansion_terms += terms
        rows = self._match_rows(_combine(exprs, negs), where, params, 120)
        rows = [r for r in rows if r["id"] not in seen]
        out = self._build(rows, [], q, groups=groups)
        factor = 0.6 if level == "proximidade" else 0.4
        for r in out:
            seen.add(r.segment_id)
            ft = fold(r.quote + " " + r.anchor_text)
            hits = [v for k, v in reasons.items() if k and k in ft]
            r.origin = level
            r.score = round(r.score * factor, 4)
            rel = "proximidade temática" if level == "proximidade" else "relação conceptual entre temas"
            if hits:
                term, orig, theme = hits[0]
                r.expansion_reason = f"Encontrado por expansão ({rel}): «{term}», tema «{theme}», a partir de «{orig}»."
            else:
                r.expansion_reason = f"Encontrado por expansão ({rel})."
            r.justification.insert(0, r.expansion_reason)
            r.matched_terms = [h[0] for h in hits]
        return out[:30]

    def _audit(self, q: SearchQuery, strategy: list, n_direct: int, n_expanded: int) -> None:
        import json as _json
        from datetime import datetime as _dt
        filters = {k: v for k, v in q.__dict__.items() if v and k not in ("text", "audit", "limit")}
        try:
            self.conn.execute("INSERT INTO search_audit(created_at, query, filters, strategy, direct_count, "
                              "expanded_count) VALUES (?,?,?,?,?,?)",
                              (_dt.now().isoformat(timespec="seconds"), q.text,
                               _json.dumps(filters, ensure_ascii=False, default=str),
                               _json.dumps(strategy, ensure_ascii=False), n_direct, n_expanded))
        except sqlite3.Error:
            pass

    # ------------------------------------------------------------------
    def search_documents(self, q: SearchQuery) -> list[DocumentHit]:
        """Pesquisa ao nível do documento: todos os elementos da pesquisa têm de ocorrer no documento,
        mas podem estar em secções diferentes. Inclui os resultados encontrados por expansão."""
        groups, negs, has_or = parse_groups(q.text, self.taxonomy) if q.text.strip() else ([], [], False)
        where, params = self._filters(q)
        seg_results = self.search(SearchQuery(**{**q.__dict__, "limit": max(q.limit, 200)}))
        by_doc: dict[int, list[SearchResult]] = {}
        for r in seg_results:
            by_doc.setdefault(r.document_id, []).append(r)
        distributed: dict[int, list] = {}
        if len(groups) > 1 and not has_or:
            per_group: list[dict[int, tuple[float, int]]] = []
            for g in groups:
                expr = _combine([g.expr], negs)
                rows = self.conn.execute(
                    "SELECT s.id, s.document_id, bm25(segments_fts, 1.0, 0.6, 0.4, 0.35) AS rank "
                    "FROM segments_fts JOIN segments s ON s.id = segments_fts.rowid JOIN documents d ON d.id=s.document_id "
                    "WHERE segments_fts MATCH ? " + "".join(" AND " + w for w in where) + " ORDER BY rank LIMIT 3000",
                    [expr] + params).fetchall()
                best: dict[int, tuple[float, int]] = {}
                for r in rows:
                    if r["document_id"] not in best or r["rank"] < best[r["document_id"]][0]:
                        best[r["document_id"]] = (r["rank"], r["id"])
                per_group.append(best)
            common = set(per_group[0])
            for b in per_group[1:]:
                common &= set(b)
            for did in common:
                if did in by_doc:
                    continue
                distributed[did] = [b[did] for b in per_group]
        hits: list[DocumentHit] = []
        for did, segs in by_doc.items():
            hits.append(self._doc_hit(did, segs, groups, origin=segs[0].origin))
        if distributed:
            ids = [sid for v in distributed.values() for _, sid in v]
            rows = list(_chunked(self.conn, self._SELECT + "0.0 AS rank, NULL AS snip FROM segments s "
                                 "JOIN documents d ON d.id=s.document_id WHERE s.id IN ({})", ids))
            built = {r.segment_id: r for r in self._build(rows, [t for g in groups for t in g.terms], q,
                                                          groups=groups, group_dupes=False)}
            for did, pairs in distributed.items():
                segs = [built[sid] for _, sid in pairs if sid in built]
                if not segs:
                    continue
                score = sum(-rank for rank, _ in pairs) * 0.8
                for s_ in segs:
                    s_.score = round(score / len(segs), 4)
                h = self._doc_hit(did, segs, groups, origin="direto")
                h.score = round(score, 4)
                h.reasons.insert(0, "Os termos da pesquisa ocorrem em secções diferentes do documento: "
                                 + "; ".join(f"«{g.raw}» em {s_.location or s_.kind_label}" for g, s_ in zip(groups, segs)))
                hits.append(h)
        direct = sorted([h for h in hits if h.origin == "direto"], key=lambda h: -h.score)
        expanded = sorted([h for h in hits if h.origin != "direto"], key=lambda h: -h.score)
        return (direct + expanded)[:q.limit]

    def _doc_hit(self, did: int, segs: list[SearchResult], groups, origin: str) -> DocumentHit:
        import json as _json
        segs = sorted(segs, key=lambda r: -r.score)
        b = segs[0]
        row = self.conn.execute("SELECT class_explanation, class_categories FROM documents WHERE id=?", (did,)).fetchone()
        cats = _json.loads(row["class_categories"] or "[]") if row else []
        ft = fold(" ".join(s.quote + " " + s.anchor_text for s in segs))
        matched = [g.raw for g in groups if any(fold(t) in ft for t in (g.concept or g.terms))]
        reasons = []
        if origin == "direto" and matched:
            reasons.append("Corresponde a: " + ", ".join(f"«{m}»" for m in matched))
        if origin != "direto" and b.expansion_reason:
            reasons.append(b.expansion_reason)
        if len(segs) > 1:
            reasons.append(f"{len(segs)} excertos relevantes no documento")
        authors = sorted({s.author_display for s in segs if s.author_status == "autorizado"})
        return DocumentHit(
            document_id=did, score=round(sum(s.score for s in segs[:3]), 4), title=b.title, filename=b.filename,
            paths=b.paths, family_label=b.family_label, classification=b.classification,
            class_confidence=b.class_confidence, categories=cats,
            explanation=(row["class_explanation"] or "") if row else "", is_institutional=b.is_institutional,
            sections=list(dict.fromkeys(s.section for s in segs if s.section))[:6], segments=segs[:5],
            groups_matched=matched, origin=origin, reasons=reasons, provenance=b.provenance,
            date=b.comment_date or b.doc_created or b.doc_modified, authors=authors)

    # ------------------------------------------------------------------
    def _build(self, rows, terms: list[str], q: SearchQuery, groups: list[QueryGroup] | None = None,
               group_dupes: bool = True) -> list[SearchResult]:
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
        groups = groups or []
        q_themes = {t for g in groups for t in g.themes}
        phrase = fold(" ".join(g.raw for g in groups)) if len(groups) > 1 else ""
        results: list[SearchResult] = []
        for r in rows:
            # Relevância textual (BM25) é o critério principal. Os reforços seguintes só reordenam resultados
            # que já correspondem à pesquisa; a classificação institucional e a autoria têm peso mínimo, para
            # não confundir relevância textual com relevância institucional. A data não influencia a ordem.
            score = -float(r["rank"] or 0.0)
            ftext = fold(r["text"] + " " + (r["anchor_text"] or ""))
            signals = []
            boost = 1.0
            if phrase and phrase in ftext:
                boost += 0.25
                signals.append("expressão completa encontrada")
            elif groups and all(any(fold(t) in ftext for t in (g.concept or g.terms)) for g in groups):
                boost += 0.1
            if groups and fold(r["heading"] or "") and any(
                    fold(t) in fold(r["heading"]) for g in groups for t in (g.concept or g.terms)):
                boost += 0.1
                signals.append("termo no título da secção")
            if q_themes:
                seg_th = {t[0] for t in themes.get(r["id"], [])}
                if seg_th & q_themes:
                    boost += 0.15
                    signals.append("tema coincidente")
            if r["kind"] in ("comentario", "resposta", "insercao", "anotacao_pdf", "nota_celula"):
                boost += 0.05
            if r["author_status"] == "autorizado" or r["visibility"] == "institucional":
                boost += 0.03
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
            akind = r["author_kind"] if "author_kind" in r.keys() else None
            if r["kind"] == "email_citado":
                author_display = (f"{r['author_raw']} (indicado no texto citado; não verificado"
                                  + ("; não autorizado)" if r["author_status"] == "nao_autorizado" else ")")
                                  if r["author_raw"] else "Autoria desconhecida (texto citado)")
            elif vis == "institucional" and r["author_status"] == "autorizado" and akind == "grupo":
                a = self.authors.get(r["author_id"] or "", {})
                author_display = f"{a.get('name') or r['author_raw']} (identificação de grupo; autoria individual não identificada)"
            elif vis == "institucional" and r["author_status"] != "autorizado":
                author_display = "Autoria individual não identificada"
            elif r["author_status"] == "autorizado":
                a = self.authors.get(r["author_id"] or "", {})
                author_display = a.get("name") or r["author_raw"] or ""
            elif r["author_status"] == "nao_autorizado":
                author_display = f"{r['author_raw']} (não autorizado)" if q.include_hidden else "Autor não autorizado"
            else:
                author_display = "Autoria desconhecida"
            matched = [t for t, ft in zip(terms, folded_terms) if ft and ft in ftext]
            classification = " / ".join(labels)
            if r["doc_kind"]:
                classification = (classification + " · " if classification else "") + DOC_KIND_LABELS.get(r["doc_kind"], r["doc_kind"])
            seg_themes = themes.get(r["id"], [])
            just = self._justify(r, matched, seg_themes, labels, classification, author_display)
            if signals:
                just.insert(1 if matched else 0, "Relevância textual reforçada: " + ", ".join(signals))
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
                justification=just, matched_terms=matched, extra=extra,
                categories=json.loads(r["class_categories"] or "[]") if "class_categories" in r.keys() else [],
                author_kind=akind or "", provenance=r["provenance"] or ""))
        if q.sort == "data_recente":
            results.sort(key=lambda x: (x.comment_date or x.doc_created or x.doc_modified or ""), reverse=True)
        elif q.sort == "data_antiga":
            results.sort(key=lambda x: (x.comment_date or x.doc_created or x.doc_modified or "9999"))
        else:
            results.sort(key=lambda x: -x.score)
        if q.group_duplicates and group_dupes:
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
        """Conversa completa de um comentário: comentário de origem e todas as respostas, incluindo respostas a
        respostas, por ordem de leitura (cada resposta a seguir àquela a que responde), com o nível de cada uma."""
        r = self.conn.execute("SELECT id, parent_id, document_id FROM segments WHERE id=?", (segment_id,)).fetchone()
        if r is None:
            return []
        root, seen = r["id"], {r["id"]}
        parent = r["parent_id"]
        while parent and parent not in seen:  # subir até à raiz (proteção contra ciclos)
            seen.add(parent)
            root = parent
            row = self.conn.execute("SELECT parent_id FROM segments WHERE id=?", (parent,)).fetchone()
            parent = row["parent_id"] if row else None
        return self.conn.execute(
            "WITH RECURSIVE conv(id, depth, path) AS ("
            "  SELECT id, 0, printf('%010d', id) FROM segments WHERE id=? AND document_id=?"
            "  UNION ALL SELECT s.id, c.depth + 1, c.path || '/' || printf('%s%010d', COALESCE(s.date, ''), s.id) "
            "  FROM segments s JOIN conv c ON s.parent_id=c.id WHERE c.depth < 50) "
            "SELECT s.id, s.kind, s.text, s.author_raw, s.author_status, s.visibility, s.date, conv.depth "
            "FROM conv JOIN segments s ON s.id=conv.id ORDER BY conv.path", (root, r["document_id"])).fetchall()


def clear_search_history(conn: sqlite3.Connection) -> int:
    """Elimina o histórico local de pesquisas. Devolve o número de registos eliminados."""
    n = conn.execute("DELETE FROM search_audit").rowcount
    try:
        conn.execute("VACUUM")  # remove também o texto das páginas libertadas do ficheiro
    except sqlite3.Error:
        pass
    return n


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
