"""Deteção de documentos autónomos de contributos (GIM, GIN, DGII-GIN, CIG).

Os padrões vêm do ficheiro editável priority_document_patterns.yaml. A
classificação combina evidências de várias zonas do documento, com pesos
diferentes, e nunca se baseia apenas na presença isolada da sigla.

Níveis de confiança:
  forte           sigla de grupo numa zona forte (ficheiro, título, assunto,
                  metadados, cabeçalho, primeiras páginas) e contexto de
                  contributo também numa zona forte
  provável        sigla numa zona forte e contexto de contributo só no corpo;
                  sigla só no corpo com contexto forte; ou CIG (ambíguo) com
                  contexto forte
  possível        sigla numa zona forte em documento extenso sem contexto;
                  contexto de contributo sem sigla; mensagens de correio
  não confirmada  sigla encontrada sem qualquer contexto de contributo

Só «forte» e «provável» contam como contributo institucional (visível na
pesquisa normal). Os restantes ficam disponíveis para validação manual.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .text import fold

FORTE = "forte"
PROVAVEL = "provável"
POSSIVEL = "possível"
NAO_CONFIRMADA = "não confirmada"
CONFIRMADA = "confirmada manualmente"
REJEITADA = "rejeitada manualmente"
CONFIDENCE_LABELS = {
    FORTE: "Correspondência forte", PROVAVEL: "Correspondência provável", POSSIVEL: "Possível correspondência",
    NAO_CONFIRMADA: "Correspondência não confirmada", CONFIRMADA: "Confirmada manualmente",
    REJEITADA: "Rejeitada manualmente",
}

DEFAULT_ZONE_WEIGHTS = {"ficheiro": 4, "titulo": 3, "assunto": 3, "metadados": 3, "cabecalho": 2, "inicio": 2, "corpo": 1}
STRONG_ZONES = {"ficheiro", "titulo", "assunto", "metadados", "cabecalho", "inicio"}
ZONE_LABELS = {"ficheiro": "nome do ficheiro", "titulo": "título", "assunto": "assunto",
               "metadados": "metadados (autor/empresa)", "cabecalho": "cabeçalho/rodapé",
               "inicio": "primeiras páginas", "corpo": "conteúdo integral"}

# Designações usadas quando o ficheiro de padrões não as define.
DOC_KIND_LABELS = {
    "resposta_consulta": "Resposta a consulta",
    "position_paper": "Documento de posição",
    "parecer": "Parecer",
    "comentarios_consolidados": "Comentários consolidados",
    "contributo_tecnico": "Contributo técnico",
    "contributo": "Contributo",
    "observacoes": "Observações",
    "consulta_publica": "Relacionado com consulta pública",
}

_B = r"(?<![A-Za-z0-9])"
_E = r"(?![A-Za-z0-9])"


CATEGORY_OF_KIND = {
    "resposta_consulta": "Consulta pública", "consulta_publica": "Consulta pública",
    "parecer": "Parecer", "position_paper": "Documento de posição",
}


@dataclass
class Classification:
    labels: list[str] = field(default_factory=list)
    doc_kind: str | None = None
    score: float = 0.0
    confidence: str | None = None
    is_institutional: bool = False
    evidence: list[dict] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    structure: list[str] = field(default_factory=list)
    explanation: str = ""

    @property
    def summary(self) -> str:
        parts = []
        if self.labels:
            parts.append("/".join(self.labels))
        if self.doc_kind:
            parts.append(DOC_KIND_LABELS.get(self.doc_kind, self.doc_kind))
        return " · ".join(parts)


@dataclass
class _Group:
    label: str
    institutional: bool
    ambiguous: bool
    patterns: list[re.Pattern]


def _filename_text(name: str) -> str:
    stem = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", name or "")
    return re.sub(r"[_.+]+", " ", stem)


def _phrase_regex(phrase: str) -> str:
    words = [re.escape(w) for w in fold(phrase).split()]
    return r"(?<!\w)" + r"[\s_\-./]+".join(words) + r"(?!\w)"


class Classifier:
    def __init__(self, patterns: dict | None = None, extra_terms: list[dict] | None = None):
        if patterns is None:
            from ..config import default_patterns
            patterns = default_patterns()
        self.weights = dict(DEFAULT_ZONE_WEIGHTS)
        self.weights.update(patterns.get("pesos_zonas") or {})
        lim = patterns.get("limiares") or {}
        self.long_doc = int(lim.get("documento_extenso_palavras", 300))
        self.strong_ctx = float(lim.get("contexto_forte", 2))
        self.strong_struct = float(lim.get("estrutura_forte", 3))
        self.signals = [(str(x.get("nome", "")), float(x.get("peso", 1)), int(x.get("minimo", 1)),
                         [re.compile(r) for r in x.get("regex") or []]) for x in patterns.get("sinais_estruturais") or []]
        pen = patterns.get("penalizacoes") or {}
        self.penalties = [re.compile(r) for r in pen.get("regex") or []]
        self.penalties_start = [re.compile(r) for r in pen.get("inicio") or []]
        self.groups: list[_Group] = []
        for g in patterns.get("grupos") or []:
            pats = [re.compile(_B + p + _E) for p in g.get("expressoes") or []]
            self.groups.append(_Group(str(g["rotulo"]), bool(g.get("institucional", True)),
                                      bool(g.get("ambiguo", False)), pats))
        self.contrib: list[tuple[str, re.Pattern, int]] = []
        for t in patterns.get("tipos_documentais") or []:
            kind = t["tipo"]
            if t.get("designacao"):
                DOC_KIND_LABELS.setdefault(kind, t["designacao"])
            w = int(t.get("peso", 2))
            for ph in t.get("frases") or []:
                if fold(ph):
                    self.contrib.append((kind, re.compile(_phrase_regex(ph)), w))
            for rx in t.get("regex") or []:
                self.contrib.append((kind, re.compile(rx), w))
        for t in extra_terms or []:
            if fold(t.get("term", "")):
                self.contrib.append((t.get("doc_kind", "contributo"), re.compile(_phrase_regex(t["term"])),
                                     int(t.get("weight", 2))))

    def classify(self, *, filename: str, title: str = "", subject: str = "", author: str = "",
                 company: str = "", header_text: str = "", first_text: str = "", full_text: str = "",
                 word_count: int = 0, family: str = "") -> Classification:
        zones = {
            "ficheiro": _filename_text(filename),
            "titulo": title or "",
            "assunto": subject or "",
            "metadados": " ".join(x for x in (author, company) if x),
            "cabecalho": header_text or "",
            "inicio": first_text or "",
            "corpo": full_text or "",
        }
        group_w: dict[str, float] = {}
        group_strong: dict[str, float] = {}
        kind_w: dict[str, float] = {}
        ctx_strong = 0.0
        ctx_any = 0.0
        evidence: list[dict] = []
        for zone, text in zones.items():
            if not text:
                continue
            w = self.weights.get(zone, 1)
            ci = zone in ("ficheiro", "titulo", "assunto", "metadados")
            probe = text.upper() if ci else text
            for g in self.groups:
                matches = [m for p in g.patterns for m in p.finditer(probe)]
                if not matches:
                    continue
                n = min(len(matches), 3) if zone == "corpo" else 1
                group_w[g.label] = group_w.get(g.label, 0) + w * n
                if zone in STRONG_ZONES:
                    group_strong[g.label] = group_strong.get(g.label, 0) + w
                m = matches[0]
                evidence.append({"zona": ZONE_LABELS[zone], "tipo": "grupo", "valor": g.label,
                                 "excerto": _excerpt(text, m.start(), m.end())})
            ft = fold(text)
            seen_kinds = set()
            for kind, pat, kw in self.contrib:
                ms = list(pat.finditer(ft))
                if not ms or kind in seen_kinds:
                    continue
                seen_kinds.add(kind)
                n = min(len(ms), 3) if zone == "corpo" else 1
                kind_w[kind] = kind_w.get(kind, 0) + w * kw * n / 2
                ctx_any += w * kw / 2
                if zone in STRONG_ZONES:
                    ctx_strong += w * kw / 2
                evidence.append({"zona": ZONE_LABELS[zone], "tipo": "contributo",
                                 "valor": DOC_KIND_LABELS.get(kind, kind),
                                 "excerto": _excerpt(ft, ms[0].start(), ms[0].end())})

        # sinais estruturais (independentes da sigla e do nome do ficheiro)
        body = fold((first_text or "") + "\n" + (full_text or ""))
        structure: list[str] = []
        struct_score = 0.0
        for name, weight, minimum, pats in self.signals:
            n = sum(len(p.findall(body)) for p in pats)
            if n >= minimum:
                structure.append(name)
                struct_score += weight
                evidence.append({"zona": "estrutura do documento", "tipo": "estrutura", "valor": name,
                                 "excerto": f"{n} ocorrência(s)"})
        names = [fold(_filename_text(filename)).strip(), fold(title or "").strip()]
        penalised = any(p.search(n) for p in self.penalties for n in names if n) or \
            any(p.search(n) for p in self.penalties_start for n in names if n)
        if penalised:
            evidence.append({"zona": "título/nome do ficheiro", "tipo": "penalização",
                             "valor": "ata, presenças ou agenda", "excerto": title or filename})

        # DGII-GIN contém "GIN": não contar duas vezes a mesma ocorrência
        if "DGII-GIN" in group_w and "GIN" in group_w and group_w["GIN"] <= group_w["DGII-GIN"]:
            group_w.pop("GIN")
            group_strong.pop("GIN", None)

        is_email = family == "email"
        long_doc = word_count >= self.long_doc
        strong_ctx = ctx_strong >= self.strong_ctx or struct_score >= self.strong_struct
        if struct_score:
            ctx_any += struct_score
        labels = [g.label for g in self.groups if g.label in group_w]
        level = None
        for g in self.groups:
            if g.label not in group_w or not g.institutional:
                continue
            in_strong = bool(group_strong.get(g.label))
            if is_email:
                cand = POSSIVEL if ctx_any else NAO_CONFIRMADA
            elif penalised:  # atas, agendas, presenças: nunca contributos (decisão da auditoria 0.3.0)
                cand = NAO_CONFIRMADA
            elif g.ambiguous:
                cand = PROVAVEL if (in_strong and strong_ctx) else (POSSIVEL if ctx_any else NAO_CONFIRMADA)
            elif in_strong and strong_ctx:
                cand = FORTE
            elif (in_strong and ctx_any) or strong_ctx:
                cand = PROVAVEL
            elif (in_strong and long_doc) or ctx_any:
                cand = POSSIVEL
            else:
                cand = NAO_CONFIRMADA
            level = _best(level, cand)
        if level is None and strong_ctx and not penalised and not is_email:
            level = POSSIVEL  # contributo sem identificação de grupo

        doc_kind = None
        if kind_w:
            ranked = sorted(kind_w.items(), key=lambda kv: -kv[1])
            doc_kind = ranked[0][0]
            if doc_kind == "consulta_publica" and len(ranked) > 1:
                doc_kind = ranked[1][0]
        score = sum(group_w.values()) + sum(kind_w.values()) + (2 if word_count >= 800 else 1 if long_doc else 0) \
            - (3 if is_email else 0)
        score += struct_score
        cls = Classification(labels=labels, doc_kind=doc_kind, score=round(score, 1), confidence=level,
                             is_institutional=level in (FORTE, PROVAVEL), evidence=evidence[:24],
                             structure=structure)
        cls.categories = self._categories(cls, strong_ctx, long_doc)
        cls.explanation = explain(cls, group_strong, penalised)
        return cls

    @staticmethod
    def _categories(c: Classification, strong_ctx: bool, long_doc: bool) -> list[str]:
        if c.confidence is None:
            return []
        cats = [g for g in c.labels if c.confidence != NAO_CONFIRMADA]
        if c.doc_kind in CATEGORY_OF_KIND:
            cats.append(CATEGORY_OF_KIND[c.doc_kind])
        if c.confidence in (FORTE, PROVAVEL, POSSIVEL) and (strong_ctx or long_doc) and c.doc_kind != "consulta_publica":
            cats.append("Contributo autónomo")
        if not cats:
            cats.append("Documento relacionado")
        return list(dict.fromkeys(cats))


_ORDER = {NAO_CONFIRMADA: 0, POSSIVEL: 1, PROVAVEL: 2, FORTE: 3}


def explain(c: Classification, group_strong: dict, penalised: bool) -> str:
    """Explicação legível da classificação (sem inventar: só descreve as evidências encontradas)."""
    if c.confidence is None:
        return "Sem evidência de contributo."
    zones = {}
    for e in c.evidence:
        zones.setdefault(e["tipo"], []).append(e)
    parts = [f"{CONFIDENCE_LABELS.get(c.confidence, c.confidence)}."]
    if c.labels:
        where = sorted({e["zona"] for e in zones.get("grupo", [])})
        parts.append(f"Sigla {'/'.join(c.labels)} encontrada em: {', '.join(where)}.")
    else:
        parts.append("Sem sigla GIM/GIN/CIG.")
    ctx = sorted({f"{e['valor']} ({e['zona']})" for e in zones.get("contributo", [])})
    if ctx:
        parts.append("Contexto de contributo: " + "; ".join(ctx[:5]) + ".")
    if c.structure:
        parts.append("Estrutura de contributo: " + ", ".join(c.structure) + ".")
    if penalised:
        parts.append("Título ou nome indicam ata, presenças ou agenda.")
    if c.confidence in (POSSIVEL, NAO_CONFIRMADA):
        parts.append("Requer validação manual.")
    return " ".join(parts)


def _best(a: str | None, b: str) -> str:
    if a is None:
        return b
    return a if _ORDER[a] >= _ORDER[b] else b


def _excerpt(text: str, start: int, end: int, radius: int = 60) -> str:
    a = max(0, start - radius)
    b = min(len(text), end + radius)
    s = text[a:b].replace("\n", " ").strip()
    return ("…" if a > 0 else "") + s + ("…" if b < len(text) else "")
