"""Relações entre documentos, calculadas localmente a partir do índice.

Tipos (do mais forte para o mais fraco):
  duplicado exato      o mesmo conteúdo textual (ficheiros diferentes)
  duplicado            conteúdo praticamente idêntico
  versão confirmada    mesmo nome base ou título E parágrafos substanciais em comum
  mesma conversa       mensagens de correio da mesma conversa
  possível versão      muitos parágrafos em comum sem nome igual, ou nome igual com poucos parágrafos em comum
  referência cruzada   ambos citam o mesmo identificador (ex.: BoR (24) 123) ou um cita o título do outro
  relacionado          temas e entidades comuns e vocabulário característico semelhante
  terminologia comum   apenas vocabulário semelhante (relação fraca)
  nomes iguais         mesmo nome ou título, mas conteúdo diferente: documentos independentes, nunca versões

O nome do ficheiro, sozinho, nunca torna dois documentos versões um do outro. Parágrafos repetidos em muitos
documentos (avisos, rodapés, modelos) não contam como conteúdo comum.

Só são devolvidos documentos com conteúdo visível pelas regras de autoria (salvo pedido expresso).
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

from ..core.text import STOPWORDS, fold

TYPE_LABELS = {
    "duplicado_exato": "Duplicado exato (o mesmo conteúdo)",
    "duplicado": "Duplicado (conteúdo praticamente idêntico)",
    "versao": "Versão confirmada (nome e conteúdo em comum)",
    "conversa": "Mesma conversa de correio",
    "possivel_versao": "Possível versão (por confirmar)",
    "referencia": "Referência cruzada",
    "relacionado": "Documento relacionado",
    "terminologia": "Apenas terminologia comum",
    "nomes_iguais": "Independentes com nome igual",
}
_ORDER = {"duplicado_exato": 0, "duplicado": 1, "versao": 2, "conversa": 3, "possivel_versao": 4, "referencia": 5,
          "relacionado": 6, "terminologia": 7, "nomes_iguais": 8}
CONFIRMED_OVERLAP = 0.3   # parágrafos em comum para confirmar uma versão com nome ou título igual
POSSIBLE_OVERLAP = 0.5    # parágrafos em comum para uma possível versão sem nome igual
MIN_SHARED = 0.1          # abaixo disto, um nome igual indica documentos independentes
GENERIC_TITLES = {"", "documento", "texto", "nota", "notas", "memo", "rascunho", "seguimento", "relatorio",
                  "documento de trabalho", "apresentacao", "sem titulo", "untitled", "draft"}
_GENERIC_ENTITIES = {"ANACOM", "Governo"}
_VERSION_TOKENS = re.compile(r"\b(v\d+|versao\s*\d*|version\s*\d*|rev\d*|final|draft|rascunho|copia|copy|"
                             r"\d{4}[-_]?\d{2}[-_]?\d{2}|\(\d+\))\b")


@dataclass
class Relation:
    document_id: int
    type: str
    reasons: list[str]
    score: float
    title: str = ""
    filename: str = ""
    path: str = ""
    date: str = ""
    is_institutional: bool = False
    authors: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        return TYPE_LABELS[self.type]


def _base_name(name: str) -> str:
    stem = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", name or "")
    stem = fold(re.sub(r"[_\-.+]+", " ", stem))
    stem = _VERSION_TOKENS.sub(" ", stem)
    return re.sub(r"\s+", " ", stem).strip()


def _ensure_vocab(conn) -> None:
    conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS segments_vocab USING fts5vocab(segments_fts, 'row')")


class RelationFinder:
    def __init__(self, conn, authors: dict[str, dict] | None = None):
        self.conn = conn
        self.authors = authors or {}
        _ensure_vocab(conn)
        self.n_segments = max(1, conn.execute("SELECT COUNT(*) FROM segments").fetchone()[0])
        n_docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        limit = max(4, int(n_docs * 0.05))
        self.common_limit = limit  # acima disto, um texto comum a muitos documentos não é uma citação
        self.boilerplate = {r[0] for r in conn.execute(
            "SELECT text_hash FROM segments WHERE length(text) >= 40 GROUP BY text_hash "
            "HAVING COUNT(DISTINCT document_id) > ?", (limit,))}

    # ------------------------------------------------------------------
    def _doc(self, did: int) -> dict:
        r = self.conn.execute(
            "SELECT d.id, d.title, d.sha256, d.thread_key, d.created_at, d.modified_at, d.is_institutional, "
            "(SELECT name FROM files f WHERE f.document_id=COALESCE(d.parent_id, d.id) LIMIT 1) AS name, "
            "(SELECT path FROM files f WHERE f.document_id=COALESCE(d.parent_id, d.id) LIMIT 1) AS path, "
            "d.attachment_name FROM documents d WHERE d.id=?", (did,)).fetchone()
        return dict(r) if r else {}

    def _hashes(self, did: int) -> set[str]:
        return {r[0] for r in self.conn.execute(
            "SELECT text_hash FROM segments WHERE document_id=? AND length(text) >= 40 AND kind IN "
            "('corpo','titulo','tabela','diapositivo','celula','email_corpo','pagina_ocr')", (did,))} - self.boilerplate

    def _full_text(self, did: int) -> str:
        """Impressão do texto integral (todos os parágrafos, por ordem), para os duplicados exatos."""
        return "|".join(r[0] for r in self.conn.execute(
            "SELECT text_hash FROM segments WHERE document_id=? AND kind IN "
            "('corpo','titulo','tabela','diapositivo','celula','email_corpo','pagina_ocr') ORDER BY ordinal", (did,)))

    def _refs(self, did: int) -> tuple[set[str], set[str]]:
        refs, ents = set(), set()
        for (e,) in self.conn.execute("SELECT DISTINCT e.entity FROM segment_entities e JOIN segments s "
                                      "ON s.id=e.segment_id WHERE s.document_id=?", (did,)):
            if re.search(r"\d", e):
                refs.add(e)
            elif e not in _GENERIC_ENTITIES:
                ents.add(e)
        return refs, ents

    def _themes(self, did: int) -> set[str]:
        return {r[0] for r in self.conn.execute(
            "SELECT DISTINCT st.theme_id FROM segment_themes st JOIN segments s ON s.id=st.segment_id "
            "WHERE s.document_id=?", (did,))}

    def _visible_docs(self, include_hidden: bool) -> set[int] | None:
        if include_hidden:
            return None
        return {r[0] for r in self.conn.execute(
            "SELECT DISTINCT document_id FROM segments WHERE visibility IN ('autorizado','institucional')")}

    def key_terms(self, did: int, n: int = 12) -> list[str]:
        text = " ".join(r[0] for r in self.conn.execute(
            "SELECT text FROM segments WHERE document_id=? ORDER BY ordinal LIMIT 400", (did,)))
        toks = [t for t in re.findall(r"\w+", fold(text)) if len(t) >= 5 and not t.isdigit()
                and t not in STOPWORDS and t not in ("exemplo", "ficticio", "avaliacao", "demonstracao")]
        tf = Counter(toks)
        scored = []
        for term, c in tf.most_common(120):
            row = self.conn.execute("SELECT doc FROM segments_vocab WHERE term=?", (term,)).fetchone()
            df = row[0] if row else 1
            scored.append((c * math.log((self.n_segments + 1) / (df + 0.5)), term))
        return [t for _, t in sorted(scored, reverse=True)[:n]]

    # ------------------------------------------------------------------
    def related(self, did: int, include_hidden: bool = False, limit: int = 15) -> list[Relation]:
        me = self._doc(did)
        if not me:
            return []
        visible = self._visible_docs(include_hidden)
        my_hashes = self._hashes(did)
        my_refs, my_ents = self._refs(did)
        my_themes = self._themes(did)
        my_base = _base_name(me.get("attachment_name") or me.get("name") or "")
        my_title = fold(me.get("title") or "")
        cands: dict[int, dict] = {}
        overlaps: dict[int, float] = {}

        def cand(other: int) -> dict | None:
            if other == did or (visible is not None and other not in visible):
                return None
            return cands.setdefault(other, {"types": set(), "reasons": [], "score": 0.0})

        # conteúdo comum (duplicados e versões)
        if my_hashes:
            for other, n in self.conn.execute(
                    f"SELECT document_id, COUNT(DISTINCT text_hash) FROM segments WHERE text_hash IN "
                    f"({','.join('?' * len(my_hashes))}) AND document_id != ? GROUP BY document_id",
                    [*my_hashes, did]):
                c = cand(other)
                if c is None:
                    continue
                theirs = self._hashes(other)
                overlap = n / max(1, min(len(my_hashes), len(theirs)))
                ratio = min(len(my_hashes), len(theirs)) / max(1, max(len(my_hashes), len(theirs)))
                overlaps[other] = overlap
                if theirs == my_hashes and self._full_text(other) == self._full_text(did):
                    c["types"].add("duplicado_exato")
                    c["reasons"].append("O mesmo conteúdo textual.")
                elif overlap >= 0.9 and ratio >= 0.9:
                    c["types"].add("duplicado")
                    c["reasons"].append("Conteúdo praticamente idêntico.")
                elif overlap >= POSSIBLE_OVERLAP:
                    c["types"].add("possivel_versao")
                    c["reasons"].append(f"{int(overlap * 100)} % dos parágrafos em comum.")
                elif overlap >= MIN_SHARED:
                    c["reasons"].append(f"{int(overlap * 100)} % dos parágrafos em comum.")
                c["score"] += overlap
        # nome ou título base iguais: só confirmam uma versão se também houver conteúdo comum
        if my_base in GENERIC_TITLES:
            my_base = ""
        for r in self.conn.execute(
                "SELECT d.id, d.title, d.attachment_name, (SELECT name FROM files f WHERE f.document_id=d.id LIMIT 1) n "
                "FROM documents d WHERE d.id != ?", (did,)):
            same_base = bool(my_base) and _base_name(r["attachment_name"] or r["n"] or "") == my_base
            same_title = my_title not in GENERIC_TITLES and fold(r["title"] or "") == my_title
            if not (same_base or same_title):
                continue
            c = cand(r["id"])
            if c is None:
                continue
            why = "Mesmo nome base de ficheiro" if same_base else "Mesmo título"
            ov = overlaps.get(r["id"], 0.0)
            if ov >= CONFIRMED_OVERLAP:
                c["types"].discard("duplicado")  # quase idêntico e com o mesmo nome: versão do documento
                c["types"].add("versao")
                c["reasons"].append(f"{why} e conteúdo substancial em comum.")
                c["score"] += 0.5
            elif ov >= MIN_SHARED:
                c["types"].add("possivel_versao")
                c["reasons"].append(f"{why}, mas pouco conteúdo em comum: confirmar se é versão.")
                c["score"] += 0.2
            else:
                c["types"].add("nomes_iguais")
                c["reasons"].append(f"{why}, mas conteúdo diferente: documentos independentes, não são versões.")
        # conversa de correio
        if me.get("thread_key"):
            for (other,) in self.conn.execute("SELECT id FROM documents WHERE thread_key=? AND id != ?",
                                              (me["thread_key"], did)):
                c = cand(other)
                if c is not None:
                    c["types"].add("conversa")
                    c["reasons"].append("Mensagem da mesma conversa.")
                    c["score"] += 0.8
        # referências cruzadas
        if my_refs:
            for other, ref in self.conn.execute(
                    f"SELECT DISTINCT s.document_id, e.entity FROM segment_entities e JOIN segments s ON "
                    f"s.id=e.segment_id WHERE e.entity IN ({','.join('?' * len(my_refs))}) AND s.document_id != ?",
                    [*my_refs, did]):
                c = cand(other)
                if c is not None:
                    c["types"].add("referencia")
                    c["reasons"].append(f"Ambos referem {ref}.")
                    c["score"] += 0.7
        if my_title not in GENERIC_TITLES and len(my_title) >= 15:
            try:
                citing = [r[0] for r in self.conn.execute(
                    "SELECT DISTINCT s.document_id FROM segments_fts JOIN segments s ON s.id=segments_fts.rowid "
                    "WHERE segments_fts MATCH ? AND s.document_id != ?",
                    ('"' + " ".join(re.findall(r"\w+", my_title)) + '"', did))]
                if len(citing) > self.common_limit:
                    citing = []  # título que é um cabeçalho ou aviso comum a muitos documentos, não uma citação
                for other in citing:
                    c = cand(other)
                    if c is not None:
                        c["types"].add("referencia")
                        c["reasons"].append("Cita o título deste documento.")
                        c["score"] += 0.6
            except Exception:  # noqa: BLE001
                pass
        # vocabulário característico semelhante («mais como este»)
        terms = self.key_terms(did)
        if terms:
            expr = " OR ".join(f'"{t}"' for t in terms)
            agg: Counter = Counter()
            shared: dict[int, set[str]] = {}
            for r in self.conn.execute(
                    "SELECT s.document_id, bm25(segments_fts) AS rank, s.text FROM segments_fts JOIN segments s "
                    "ON s.id=segments_fts.rowid WHERE segments_fts MATCH ? AND s.document_id != ? "
                    "ORDER BY rank LIMIT 400", (expr, did)):
                agg[r["document_id"]] += -r["rank"]
                ft = fold(r["text"])
                shared.setdefault(r["document_id"], set()).update(t for t in terms if t in ft)
            for other, sc in agg.most_common(25):
                c = cand(other)
                if c is None:
                    continue
                common = shared.get(other, set())
                if len(common) < 2:
                    continue
                th = my_themes & self._themes(other)
                _r, ents = self._refs(other)
                ce = my_ents & ents
                if th and (len(common) >= 3 or ce):
                    c["types"].add("relacionado")
                    detail = []
                    if th:
                        detail.append(f"{len(th)} tema(s) comum(ns)")
                    if ce:
                        detail.append("entidades comuns: " + ", ".join(sorted(ce)[:4]))
                    detail.append("termos característicos: " + ", ".join(sorted(common)[:5]))
                    c["reasons"].append("; ".join(detail).capitalize() + ".")
                    c["score"] += 0.3 + min(0.3, sc / 50)
                else:
                    c["types"].add("terminologia")
                    c["reasons"].append("Partilha termos: " + ", ".join(sorted(common)[:5]) + ".")
                    c["score"] += 0.1
        out = []
        for other, c in cands.items():
            if not c["types"]:
                continue
            t = min(c["types"], key=lambda x: _ORDER[x])
            d = self._doc(other)
            authors = sorted({self.authors.get(r[0], {}).get("name", r[0]) for r in self.conn.execute(
                "SELECT DISTINCT author_id FROM segments WHERE document_id=? AND visibility='autorizado' "
                "AND author_id IS NOT NULL", (other,))})
            out.append(Relation(other, t, list(dict.fromkeys(c["reasons"])), round(c["score"], 3),
                                title=d.get("title") or "", filename=d.get("attachment_name") or d.get("name") or "",
                                path=d.get("path") or "", date=d.get("created_at") or d.get("modified_at") or "",
                                is_institutional=bool(d.get("is_institutional")), authors=authors))
        out.sort(key=lambda r: (_ORDER[r.type], -r.score))
        return out[:limit]
