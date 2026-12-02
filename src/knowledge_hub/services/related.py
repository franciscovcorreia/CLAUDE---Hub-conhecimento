"""Análise de um documento novo e procura de contributos históricos relacionados.

O documento é lido localmente (não é acrescentado ao índice). Os termos
característicos são obtidos dos temas da taxonomia encontrados no texto e das
palavras mais frequentes que não são palavras vazias; com eles faz-se uma
pesquisa alargada (OU) no índice, que devolve os contributos visíveis mais
relacionados, ordenados por BM25 e relevância.
"""
from __future__ import annotations

import os
import re
from collections import Counter
from dataclasses import dataclass, field

from ..core.classify import Classification, Classifier
from ..core.entities import find_entities
from ..core.models import ExtractedDocument
from ..core.taxonomy import Taxonomy
from ..core.text import STOPWORDS, fold, word_count
from ..extractors import FAMILY, ExtractContext, extract_file
from ..search.engine import SearchEngine, SearchQuery, SearchResult

_EXTRA_STOP = set("""ainda assim cada como desde deste desta disso dessa esse essas esses estao foram mesmo onde outras
outros pode podem sendo seja sejam sera serao sobre tambem tendo toda todas todos uma umas uns entre ate apos
would could their there these those other which about after before being where while should shall exemplo
ficticio dados demonstracao""".split())


@dataclass
class NewDocumentAnalysis:
    path: str
    title: str
    author: str
    words: int
    themes: list[tuple[str, str, list[str]]]
    entities: list[str]
    key_terms: list[str]
    classification: Classification
    notes: list[str] = field(default_factory=list)
    query: str = ""
    related: list[SearchResult] = field(default_factory=list)


def key_terms(doc: ExtractedDocument, taxonomy: Taxonomy, limit: int = 10) -> tuple[list[str], list]:
    text = doc.body_text(limit=500_000)
    hits = sorted(taxonomy.match(text), key=lambda h: -h.score)
    terms: list[str] = []
    for h in hits[:6]:
        for t in h.terms[:2]:
            if fold(t) not in {fold(x) for x in terms}:
                terms.append(t)
    words = Counter(w for w in re.findall(r"[a-zà-ÿ][a-zà-ÿ-]{4,}", text.casefold())
                    if w not in STOPWORDS and fold(w) not in _EXTRA_STOP)
    covered = " ".join(fold(t) for t in terms)
    for w, _n in words.most_common(40):
        if len(terms) >= limit:
            break
        if fold(w) not in covered:
            terms.append(w)
            covered += " " + fold(w)
    return terms[:limit], hits


def analyse_new_document(path: str, engine: SearchEngine, taxonomy: Taxonomy, classifier: Classifier,
                         ctx: ExtractContext | None = None, limit: int = 50) -> NewDocumentAnalysis:
    ext = os.path.splitext(path)[1].lower()
    doc = extract_file(path, ext, ctx)
    terms, hits = key_terms(doc, taxonomy)
    full = doc.body_text(limit=500_000)
    cls = classifier.classify(filename=os.path.basename(path), title=doc.title, subject=doc.subject,
                              author=doc.author, company=doc.company, header_text=doc.header_text,
                              first_text=doc.body_text(limit=8000), full_text=full, word_count=word_count(full),
                              family=FAMILY.get(ext, ""))
    query = " OU ".join(f'"{t}"' if " " in t else t for t in terms)
    related: list[SearchResult] = []
    if terms:
        related = engine.search(SearchQuery(text=query, limit=limit))
        same = os.path.normcase(os.path.abspath(path))
        related = [r for r in related if not any(os.path.normcase(p) == same for p in r.paths)]
    return NewDocumentAnalysis(
        path=path, title=doc.title or os.path.basename(path), author=doc.author, words=word_count(full),
        themes=[(h.theme_id, taxonomy.label(h.theme_id), h.terms[:5]) for h in hits[:8]],
        entities=find_entities(full)[:15], key_terms=terms, classification=cls, notes=doc.notes, query=query,
        related=related)
