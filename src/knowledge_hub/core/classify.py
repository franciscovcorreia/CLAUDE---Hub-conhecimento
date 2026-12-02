"""Deteção de documentos autónomos de contributos (GIM, GIN, DGII-GIN, CIG).

A classificação combina evidências de várias zonas do documento, com pesos
diferentes, em vez de procurar uma expressão literal:

  nome do ficheiro (4) > título e assunto (3) > metadados de autor/empresa (3)
  > cabeçalhos e primeiras páginas (2) > conteúdo integral (1, limitado)

Os acrónimos de grupo (GIM, GIN, CIG) só são aceites em maiúsculas no corpo do
texto, para evitar falsos positivos (por exemplo "gin" numa frase). No nome do
ficheiro e no título não se distingue maiúsculas de minúsculas.

GIM, GIN, DGII-GIN e CIG são classificados separadamente. O CIG é tratado como
ambíguo: só conta como contributo institucional quando surge junto de
expressões de contributo ou de consulta nas zonas fortes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .text import fold

ZONE_WEIGHTS = {"ficheiro": 4, "titulo": 3, "assunto": 3, "metadados": 3,
                "cabecalho": 2, "inicio": 2, "corpo": 1}
STRONG_ZONES = {"ficheiro", "titulo", "assunto", "metadados", "cabecalho", "inicio"}
ZONE_LABELS = {"ficheiro": "nome do ficheiro", "titulo": "título", "assunto": "assunto",
               "metadados": "metadados (autor/empresa)", "cabecalho": "cabeçalho/rodapé",
               "inicio": "primeiras páginas", "corpo": "conteúdo integral"}

INSTITUTIONAL_GROUPS = ("GIM", "GIN", "DGII-GIN")
ALL_GROUPS = ("GIM", "GIN", "DGII-GIN", "CIG")

_B = r"(?<![A-Za-z0-9])"
_E = r"(?![A-Za-z0-9])"
GROUP_PATTERNS = {
    "DGII-GIN": re.compile(_B + r"DGII\s*[-_/\s]?\s*GIN" + _E, re.I),
    "GIM": re.compile(_B + r"GIM" + _E),
    "GIN": re.compile(r"(?<!DGII[-_/ ])(?<!DGII)" + _B + r"GIN" + _E),
    "CIG": re.compile(_B + r"CIG" + _E),
}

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

# padrões aplicados sobre texto normalizado (minúsculas, sem acentos)
CONTRIB_PATTERNS: list[tuple[str, re.Pattern, int]] = [
    ("resposta_consulta", re.compile(r"\brespostas?\b(?:\s+\w+){0,4}\s+(?:a|ao|as|aos)?\s*(?:consultas?|questionarios?)\b"), 2),
    ("resposta_consulta", re.compile(r"\bconsultation responses?\b|\bresponses? to (?:the )?(?:\w+ ){0,2}consultations?\b|\brepl(?:y|ies) to (?:the )?(?:\w+ ){0,2}consultations?\b"), 2),
    ("position_paper", re.compile(r"\bposition papers?\b|\bdocumentos? de posicao\b|\bposicao (?:da|de|do) (?:anacom|gim|gin)\b"), 2),
    ("comentarios_consolidados", re.compile(r"\bcomentarios consolidados\b|\bconsolidated comments\b"), 2),
    ("contributo_tecnico", re.compile(r"\bcontributos? tecnicos?\b|\btechnical contributions?\b|\bnotas? tecnicas?\b|\btechnical notes?\b"), 2),
    ("parecer", re.compile(r"\bparecer(?:es)?\b"), 2),
    ("contributo", re.compile(r"\bcontribut(?:o|os|ion|ions)\b|\bcontribs?\b|\binput papers?\b|\bcontributos? (?:da|do|de) (?:equipa|anacom)\b"), 2),
    ("observacoes", re.compile(r"\bobservacoes\b|\bcomentarios (?:da|de|do) (?:anacom|gim|gin|equipa)\b"), 1),
    ("consulta_publica", re.compile(r"\bconsultas? publicas?\b|\bpublic consultations?\b|\bcall for (?:evidence|input|contributions)\b|\bconsultas? europeias?\b|\btargeted consultations?\b"), 1),
]


@dataclass
class Classification:
    labels: list[str] = field(default_factory=list)
    doc_kind: str | None = None
    score: float = 0.0
    confidence: str | None = None  # "alta", "média", "baixa"
    is_institutional: bool = False
    evidence: list[dict] = field(default_factory=list)

    @property
    def summary(self) -> str:
        parts = []
        if self.labels:
            parts.append("/".join(self.labels))
        if self.doc_kind:
            parts.append(DOC_KIND_LABELS.get(self.doc_kind, self.doc_kind))
        return " · ".join(parts)


def _filename_text(name: str) -> str:
    stem = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", name or "")
    return re.sub(r"[_.+]+", " ", stem)


class Classifier:
    def __init__(self, extra_terms: list[dict] | None = None):
        self.contrib = list(CONTRIB_PATTERNS)
        for t in extra_terms or []:
            term = fold(t.get("term", ""))
            if term:
                self.contrib.append((t.get("doc_kind", "contributo"),
                                     re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)"), int(t.get("weight", 2))))

    def classify(self, *, filename: str, title: str = "", subject: str = "",
                 author: str = "", company: str = "", header_text: str = "",
                 first_text: str = "", full_text: str = "", word_count: int = 0,
                 family: str = "") -> Classification:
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
        group_strong: dict[str, int] = {}
        kind_w: dict[str, float] = {}
        contrib_strong = 0
        evidence: list[dict] = []

        for zone, text in zones.items():
            if not text:
                continue
            w = ZONE_WEIGHTS[zone]
            case_insensitive = zone in ("ficheiro", "titulo", "assunto", "metadados")
            probe = text.upper() if case_insensitive else text
            for label, pat in GROUP_PATTERNS.items():
                matches = list(pat.finditer(probe))
                if not matches:
                    continue
                n = min(len(matches), 3) if zone == "corpo" else 1
                group_w[label] = group_w.get(label, 0) + w * n
                if zone in STRONG_ZONES:
                    group_strong[label] = group_strong.get(label, 0) + w
                m = matches[0]
                evidence.append({"zona": ZONE_LABELS[zone], "tipo": "grupo", "valor": label,
                                 "excerto": _excerpt(text, m.start(), m.end())})
            ft = fold(text)
            for kind, pat, kw in self.contrib:
                ms = list(pat.finditer(ft))
                if not ms:
                    continue
                n = min(len(ms), 3) if zone == "corpo" else 1
                kind_w[kind] = kind_w.get(kind, 0) + w * kw * n / 2
                if zone in STRONG_ZONES:
                    contrib_strong += w * kw / 2
                evidence.append({"zona": ZONE_LABELS[zone], "tipo": "contributo",
                                 "valor": DOC_KIND_LABELS.get(kind, kind),
                                 "excerto": _excerpt(ft, ms[0].start(), ms[0].end())})

        # DGII-GIN contém "GIN": não contar duas vezes a mesma ocorrência
        if "DGII-GIN" in group_w and "GIN" in group_w and group_w["GIN"] <= group_w["DGII-GIN"]:
            group_w.pop("GIN")
            group_strong.pop("GIN", None)

        length_bonus = 2 if word_count >= 800 else 1 if word_count >= 300 else 0
        is_email = family == "email"
        labels: list[str] = []
        institutional = False
        for g in INSTITUTIONAL_GROUPS:
            if g in group_w:
                labels.append(g)
                if group_strong.get(g) and (contrib_strong >= 2 or word_count >= 300) and not is_email:
                    institutional = True
        if "CIG" in group_w:
            labels.append("CIG")
            if group_strong.get("CIG") and contrib_strong >= 2 and not is_email:
                institutional = True

        doc_kind = None
        if kind_w:
            ranked = sorted(kind_w.items(), key=lambda kv: -kv[1])
            doc_kind = ranked[0][0]
            if doc_kind == "consulta_publica" and len(ranked) > 1:
                doc_kind = ranked[1][0]

        score = sum(group_w.values()) + sum(kind_w.values()) + length_bonus - (3 if is_email else 0)
        strong_group = max(group_strong.values(), default=0)
        if institutional:
            confidence = "alta" if strong_group >= 4 and contrib_strong >= 2 else "média"
        elif labels or (doc_kind and contrib_strong >= 2):
            confidence = "baixa"
        else:
            confidence = None
        return Classification(labels=labels, doc_kind=doc_kind, score=round(score, 1),
                              confidence=confidence, is_institutional=institutional,
                              evidence=evidence[:20])


def _excerpt(text: str, start: int, end: int, radius: int = 60) -> str:
    a = max(0, start - radius)
    b = min(len(text), end + radius)
    s = text[a:b].replace("\n", " ").strip()
    return ("…" if a > 0 else "") + s + ("…" if b < len(text) else "")
