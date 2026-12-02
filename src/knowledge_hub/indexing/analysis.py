"""Análise local de um documento extraído: autoria, temas, entidades,
relevância, visibilidade e classificação documental."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from ..config import Config
from ..core.authors import AUTORIZADO, NAO_AUTORIZADO, AuthorMatch, AuthorRegistry
from ..core.classify import CONFIRMADA, REJEITADA, Classification, Classifier
from ..core.entities import find_entities
from ..core.models import BODY_KINDS, ExtractedDocument
from ..core.taxonomy import Taxonomy
from ..core.text import STOPWORDS, clean_text, detect_language, fold, stem_field, text_hash, word_count

ANALYSIS_VERSION = 3  # 3: nomenclatura GIN/DGII-GIN e proveniência (versão 0.4.0)

VIS_AUTORIZADO = "autorizado"
VIS_INSTITUCIONAL = "institucional"
VIS_OCULTO = "oculto"


def visibility(kind: str, author_status: str, is_institutional: bool, author_kind: str | None = None) -> str:
    """Regra de apresentação por defeito (ver docs/ARQUITETURA.md, secção Autoria).

    Uma identificação de grupo autorizada (DGII-GIN) é tratada como contributo institucional e não como
    contributo individual.

    Decisão D1 (auditoria 0.3.0): um autor individual CONHECIDO e não autorizado exclui sempre o conteúdo da
    pesquisa normal, mesmo num documento classificado como contributo GIN. Só a autoria verdadeiramente
    desconhecida pode ser apresentada na categoria institucional («autoria individual não identificada»).
    """
    if kind == "email_citado":
        # texto de terceiros citado ou reencaminhado: o autor é apenas o indicado no próprio texto, sem
        # verificação; nunca é apresentado por defeito como contributo (lote 2 da auditoria 0.3.0)
        return VIS_OCULTO
    if author_status == AUTORIZADO:
        return VIS_INSTITUCIONAL if author_kind == "grupo" else VIS_AUTORIZADO
    if author_status == NAO_AUTORIZADO:
        return VIS_OCULTO
    if is_institutional and kind in BODY_KINDS:
        return VIS_INSTITUCIONAL
    return VIS_OCULTO


def final_relevance(base: int, author_status: str, vis: str) -> int:
    bonus = (20 if author_status == AUTORIZADO else 0) + (20 if vis == VIS_INSTITUCIONAL else 0)
    return max(0, min(100, base + bonus))


def relevance_level(value: int) -> str:
    return "alta" if value >= 60 else "média" if value >= 30 else "baixa"


@dataclass
class SegmentRow:
    ordinal: int
    kind: str
    text: str
    anchor_text: str
    heading: str
    stems: str
    text_hash: str
    author_raw: str
    author_role: str
    match: AuthorMatch
    date: str
    page: int | None
    page_approx: bool
    slide: int | None
    sheet: str
    cell: str
    location: str
    ref: str
    parent_ref: str
    base_relevance: int
    relevance: int
    visibility: str
    extra: dict
    themes: list[tuple[str, int, list[str]]]
    entities: list[str]


@dataclass
class DocumentAnalysis:
    doc_match: AuthorMatch
    classification: Classification
    language: str
    word_count: int
    provenance: str = ""
    segments: list[SegmentRow] = field(default_factory=list)
    suggestions: dict[str, tuple[str, int, str, str]] = field(default_factory=dict)


_ACRONYM = re.compile(r"(?<![\w-])[A-Z][A-Z0-9]{1,7}(?:-[A-Z0-9]{1,6})?(?![\w-])")
_IGNORE_ACRONYMS = {"PT", "EU", "UE", "EUA", "USA", "NB", "OK", "PDF", "DOC", "DOCX", "XLSX", "PPTX", "CEO",
                    "ID", "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII", "TBC", "TBD", "NA", "NR",
                    "EXEMPLO", "FC", "PG", "JD", "PS", "CC", "LM", "RE", "FW", "FWD", "CV"}


class Analyzer:
    def __init__(self, registry: AuthorRegistry, taxonomy: Taxonomy, classifier: Classifier):
        self.registry = registry
        self.taxonomy = taxonomy
        self.classifier = classifier

    @classmethod
    def from_config(cls, config: Config) -> "Analyzer":
        s = config.settings
        tax_data = config.load_taxonomy()
        return cls(AuthorRegistry(config.load_authors(), s.generic_author_names, s.allow_middle_names),
                   Taxonomy(tax_data), Classifier(config.load_patterns()))

    def analyze(self, ex: ExtractedDocument, filename: str, family: str,
                override: str | None = None) -> DocumentAnalysis:
        full = ex.body_text(limit=3_000_000)
        wc = word_count(full)
        cls = self.classifier.classify(
            filename=filename, title=ex.title, subject=ex.subject, author=ex.author, company=ex.company,
            header_text=ex.header_text, first_text=ex.body_text(limit=8000), full_text=full,
            word_count=wc, family=family)
        doc_match = self.registry.match(ex.author)
        if (not cls.labels and cls.confidence == "possível" and doc_match.status == NAO_AUTORIZADO
                and override is None):
            # contributo sem sigla, mas o documento tem autor identificado que não pertence à equipa (por
            # exemplo, carta de um operador com observações ao projeto): não é candidato a contributo da equipa
            cls.confidence = None
            cls.categories = [c for c in cls.categories if c != "Contributo autónomo"]
            cls.explanation = ("Estrutura de contributo, mas o autor do documento está identificado e não pertence "
                               "à equipa: tratado como documento de terceiros.")
        apply_override(cls, override)
        language = detect_language(full[:20000])
        match_cache: dict[str, AuthorMatch] = {}
        rows: list[SegmentRow] = []
        for i, seg in enumerate(ex.segments):
            text = clean_text(seg.text)
            if not text:
                continue
            if seg.author_role:
                raw, role = seg.author or "", seg.author_role
            elif seg.kind in BODY_KINDS:
                raw, role = ex.author or "", "autor_documento"
            else:
                raw, role = "", ""
            if raw not in match_cache:
                match_cache[raw] = self.registry.match(raw)
            m = match_cache[raw]
            theme_hits = self.taxonomy.match(text + ("\n" + seg.anchor_text if seg.anchor_text else ""))
            ents = find_entities(text)
            base = 0
            if theme_hits:
                base += min(50, 15 * len(theme_hits) + 3 * sum(min(h.score, 5) for h in theme_hits))
            if ents:
                base += 5
            if seg.kind in ("comentario", "resposta", "anotacao_pdf", "nota_celula", "insercao"):
                base += 5
            if len(text) < 40:
                base -= 10
            elif len(text) > 200:
                base += 5
            base = max(0, min(100, base))
            vis = visibility(seg.kind, m.status, cls.is_institutional, m.kind)
            rows.append(SegmentRow(
                ordinal=i, kind=seg.kind, text=text, anchor_text=clean_text(seg.anchor_text),
                heading=seg.heading or "", stems=stem_field(text + " " + (seg.heading or "")),
                text_hash=text_hash(text), author_raw=raw, author_role=role, match=m, date=seg.date or "",
                page=seg.page, page_approx=seg.page_approx, slide=seg.slide, sheet=seg.sheet or "",
                cell=seg.cell or "", location=seg.location or "", ref=seg.ref or "", parent_ref=seg.parent_ref or "",
                base_relevance=base, relevance=final_relevance(base, m.status, vis), visibility=vis,
                extra=seg.extra or {}, themes=[(h.theme_id, h.score, h.terms) for h in theme_hits], entities=ents))
        analysis = DocumentAnalysis(doc_match=doc_match, classification=cls, language=language,
                                    word_count=wc, segments=rows,
                                    provenance=provenance(doc_match, cls, rows))
        analysis.suggestions = self._suggest(rows, filename)
        return analysis

    def _suggest(self, rows: list[SegmentRow], filename: str) -> dict[str, tuple[str, int, str, str]]:
        """Termos candidatos à taxonomia (nunca aprovados automaticamente)."""
        acr: Counter = Counter()
        grams: Counter = Counter()
        examples: dict[str, str] = {}
        known = self.taxonomy.known_keys
        for r in rows:
            if r.visibility == VIS_OCULTO:
                continue
            for m in _ACRONYM.finditer(r.text):
                a = m.group(0)
                if a in _IGNORE_ACRONYMS or a.isdigit() or fold(a) in known or len(a) < 2:
                    continue
                acr[a] += 1
                examples.setdefault(a, r.text[:200])
            words = [w for w in re.findall(r"[A-Za-zÀ-ÿ][\wÀ-ÿ-]+", r.text)]
            for n in (2, 3):
                for k in range(len(words) - n + 1):
                    g = words[k:k + n]
                    lows = [w.lower() for w in g]
                    if lows[0] in STOPWORDS or lows[-1] in STOPWORDS or any(len(w) < 3 for w in lows):
                        continue
                    phrase = " ".join(lows)
                    if fold(phrase) in known:
                        continue
                    grams[phrase] += 1
                    examples.setdefault(phrase, r.text[:200])
        out: dict[str, tuple[str, int, str, str]] = {}
        for a, c in acr.items():
            out[fold(a)] = (a, c, "tema", examples[a])
        for g, c in grams.items():
            if c >= 3:
                out[fold(g)] = (g, c, "tema", examples[g])
        # variantes de designação de contributos no nome do ficheiro
        stem = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", filename)
        toks = re.split(r"[\s_\-.+]+", stem)
        for k, t in enumerate(toks):
            if t.upper() in ("GIN", "DGII"):
                window = [x for x in toks[max(0, k - 2):k + 3] if x]
                phrase = " ".join(window)
                if len(window) >= 2:
                    out["cls:" + fold(phrase)] = (phrase, 1, "classificacao", filename)
        return out


PROV_PRODUZIDO = "Documento produzido pela equipa"
PROV_INDIVIDUAL = "Contributo individual"
PROV_COLETIVO = "Contributo coletivo"
PROV_INSTITUCIONAL = "Contributo institucional (GIN)"
PROV_GRUPO = "Contributo institucional (DGII-GIN)"
PROV_POTENCIAL = "Potencialmente relevante"
PROV_MENCIONA = "Apenas menciona a equipa"
PROV_SEM = "Sem evidência"
PROVENANCES = [PROV_PRODUZIDO, PROV_INDIVIDUAL, PROV_COLETIVO, PROV_INSTITUCIONAL, PROV_GRUPO, PROV_POTENCIAL,
               PROV_MENCIONA, PROV_SEM]


def provenance(doc_match: AuthorMatch, cls: Classification, rows) -> str:
    """Proveniência do documento, separada da classificação por níveis e do filtro de autores.

    Baseia-se apenas em evidência: autoria (metadados, comentários, alterações, remetente), identificação
    institucional e contexto de contributo. Nunca inventa autoria nem atribui uma identificação de grupo
    (DGII-GIN) a uma pessoa.

    - contributo institucional: documento classificado como contributo GIN ou DGII-GIN (forte ou provável),
      ou documento cujo autor é a identificação de grupo DGII-GIN;
    - documento produzido pela equipa: o autor do documento é um membro autorizado;
    - contributo coletivo: comentários, alterações ou mensagens de dois ou mais autores autorizados (ou de
      um autor e do grupo) num documento de terceiros;
    - contributo individual: contributos de um único autor autorizado num documento de terceiros;
    - potencialmente relevante: contexto de contributo sem identificação nem autoria da equipa;
    - apenas menciona a equipa: a sigla surge sem contexto de contributo;
    - sem evidência: nenhum dos anteriores.
    """
    rows = [r for r in rows if r.kind != "email_citado"]  # autoria indicada em texto citado não é evidência
    people = {r.match.author_id for r in rows if r.match.status == AUTORIZADO and r.match.kind != "grupo"}
    group = any(r.match.status == AUTORIZADO and r.match.kind == "grupo" for r in rows)
    if cls.is_institutional:
        return PROV_GRUPO if "DGII-GIN" in cls.labels else PROV_INSTITUCIONAL
    if doc_match.status == AUTORIZADO and doc_match.kind == "grupo":
        return PROV_GRUPO
    if doc_match.status == AUTORIZADO:
        return PROV_PRODUZIDO
    if len(people) > 1 or (people and group):
        return PROV_COLETIVO
    if people:
        return PROV_INDIVIDUAL
    if group:
        return PROV_GRUPO
    if cls.confidence == "possível":
        return PROV_POTENCIAL
    if cls.labels:
        return PROV_MENCIONA
    return PROV_SEM


def apply_override(cls: Classification, override: str | None) -> None:
    if override == "confirmado":
        cls.is_institutional = True
        cls.confidence = CONFIRMADA
    elif override == "rejeitado":
        cls.is_institutional = False
        cls.confidence = REJEITADA
