"""Fichas temáticas: síntese rastreável do que existe na biblioteca sobre um tema.

Só usa conteúdo visível pelas regras de autoria (autores autorizados e documentos institucionais). A
frequência de documentos não é apresentada como posição institucional.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from ..core.models import COMMENT_KINDS, REVISION_KINDS
from ..search.engine import SearchEngine, SearchQuery, SearchResult

NOTICE = ("A frequência com que um tema surge nos documentos não representa uma posição institucional. "
          "Consulte sempre as citações originais.")


@dataclass
class SheetDocument:
    document_id: int
    filename: str
    title: str
    path: str
    count: int
    date: str
    classification: str
    is_institutional: bool


@dataclass
class ThemeSheet:
    theme_id: str
    label: str
    definition: str
    concepts: list[list[str]]
    related_themes: list[str]
    contributions: list[SearchResult] = field(default_factory=list)
    comments: list[SearchResult] = field(default_factory=list)
    documents: list[SheetDocument] = field(default_factory=list)
    institutional: list[SheetDocument] = field(default_factory=list)
    authors: list[tuple[str, int]] = field(default_factory=list)
    years: list[tuple[str, int]] = field(default_factory=list)
    references: list[tuple[str, int]] = field(default_factory=list)
    latest: list[SearchResult] = field(default_factory=list)
    notice: str = NOTICE


def build_theme_sheet(engine: SearchEngine, theme_id: str, limit: int = 500) -> ThemeSheet:
    tax = engine.taxonomy
    t = tax.by_id[theme_id]
    res = exportable(engine.search(SearchQuery(themes=[theme_id], limit=limit, expand="nunca", audit=False)))
    sheet = ThemeSheet(theme_id, t["label"], t.get("definition", ""), t.get("concepts", []),
                       [tax.label(x) for x in t.get("related", [])])
    sheet.contributions = res
    sheet.comments = [r for r in res if r.kind in COMMENT_KINDS | REVISION_KINDS | {"email_corpo"}]
    docs: dict[int, SheetDocument] = {}
    for r in res:
        d = docs.get(r.document_id)
        if d is None:
            d = docs[r.document_id] = SheetDocument(r.document_id, r.filename, r.title, r.paths[0] if r.paths else "",
                                                    0, r.doc_created or r.doc_modified, r.classification,
                                                    r.is_institutional)
        d.count += 1
    sheet.documents = sorted(docs.values(), key=lambda d: -d.count)
    sheet.institutional = [d for d in sheet.documents if d.is_institutional]
    sheet.authors = Counter(r.author_display for r in res if r.author_status == "autorizado"
                            and r.visibility == "autorizado").most_common()
    years = Counter((r.comment_date or r.doc_created or r.doc_modified or "")[:4] for r in res)
    sheet.years = sorted((y, n) for y, n in years.items() if y[:1] in "12" and len(y) == 4)
    refs = Counter(e for r in res for e in r.entities)
    sheet.references = refs.most_common(15)
    dated = [r for r in res if (r.comment_date or r.doc_created)]
    sheet.latest = sorted(dated, key=lambda r: (r.comment_date or r.doc_created), reverse=True)[:10]
    return sheet


def sheet_to_html(sheet: ThemeSheet) -> str:
    from html import escape as e

    def lst(items):
        return "<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>" if items else "<p>—</p>"

    contrib = [f"<b>{e(r.author_display)}</b> · {e((r.comment_date or r.doc_created)[:10])} · {e(r.kind_label)}<br>"
               f"«{e(r.quote[:500])}»<br><small>{e(r.filename)} · {e(r.location)}<br>{e(r.paths[0] if r.paths else '')}"
               f"</small>" for r in sheet.contributions[:60]]
    return f"""<!doctype html><html lang="pt-PT"><meta charset="utf-8"><title>Ficha temática: {e(sheet.label)}</title>
<body style="font-family:Segoe UI,Arial,sans-serif;max-width:960px;margin:24px auto;color:#1F2933">
<h1>Ficha temática: {e(sheet.label)}</h1>
<p><i>{e(sheet.notice)}</i></p>
<h2>Definição</h2><p>{e(sheet.definition) or '—'}</p>
<h2>Sinónimos e conceitos</h2>{lst(e('; '.join(c)) for c in sheet.concepts)}
<h2>Temas relacionados</h2><p>{e(', '.join(sheet.related_themes)) or '—'}</p>
<h2>Evolução anual (excertos visíveis)</h2>{lst(f"{y}: {n}" for y, n in sheet.years)}
<h2>Autores autorizados</h2>{lst(f"{e(a)}: {n}" for a, n in sheet.authors)}
<h2>Contributos institucionais GIN</h2>{lst(f"{e(d.filename)} · {e(d.classification)} · {e(d.path)}" for d in sheet.institutional)}
<h2>Documentos associados</h2>{lst(f"{e(d.filename)} ({d.count} excerto(s)) · {e(d.path)}" for d in sheet.documents[:40])}
<h2>Referências cruzadas</h2>{lst(f"{e(r)}: {n}" for r, n in sheet.references)}
<h2>Contributos históricos</h2>{lst(contrib)}
<p><small>Gerado localmente pelo Knowledge Hub. Conteúdo filtrado pelas regras de autoria.</small></p>
</body></html>"""


def exportable(results: list[SearchResult]) -> list[SearchResult]:
    """Decisão D2: as exportações só incluem conteúdo de autores autorizados ou institucional, mesmo que o
    utilizador tenha optado por ver no ecrã conteúdo de autoria não autorizada ou desconhecida."""
    return [r for r in results if r.visibility in ("autorizado", "institucional")]


def results_to_csv(results: list[SearchResult], path: str) -> int:
    """Exporta resultados para CSV compatível com o Excel (só conteúdo exportável; ver exportable)."""
    import csv
    results = exportable(results)
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["Citação", "Autor", "Tipo de autoria", "Data", "Data do documento", "Documento", "Localização",
                    "Tipo de conteúdo", "Classificação", "Temas", "Relevância", "Origem", "Justificação", "Caminho"])
        for r in results:
            w.writerow([r.quote, r.author_display, r.author_role_label, r.comment_date, r.doc_created, r.filename,
                        r.location, r.kind_label, r.classification, ", ".join(t[1] for t in r.themes),
                        f"{r.relevance_label} ({r.relevance})", r.origin, " | ".join(r.justification),
                        r.paths[0] if r.paths else ""])
    return len(results)


__all__ = ["ThemeSheet", "build_theme_sheet", "sheet_to_html", "results_to_csv"]
