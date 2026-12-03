"""Pesquisa documental: caixa central, filtros combináveis, ordenação, resultados e detalhe rastreável."""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from collections import Counter

from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QSplitter, QTabWidget, QTextBrowser, QVBoxLayout,
                               QWidget)

from ..core.classify import DOC_KIND_LABELS
from ..core.models import FAMILY_LABELS, KIND_LABELS
from ..search.engine import QueryParseError, SearchQuery, SearchResult, facet_values
from .common import AppContext, Page, warn
from .detail import ROLE, DetailDialog, ResultDelegate, action_buttons, detail_html, empty_html
from .icons import icon


def _muted(text: str) -> QLabel:
    l = QLabel(text)
    l.setObjectName("Muted")
    return l


class SearchPage(Page):
    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Pesquisa documental",
                         "Pesquise contributos, comentários e alterações. Use aspas para frases exatas, "
                         "OU para alternativas e um hífen para excluir (ex.: -rascunho).")
        top = QHBoxLayout()
        self.box = QLineEdit()
        self.box.setObjectName("SearchBox")
        self.box.setPlaceholderText("Tema ou expressão. Ex.: direitos de utilização de frequências, \"sandboxes de IA\"")
        self.box.setClearButtonEnabled(True)
        self.box.returnPressed.connect(self.run)
        self.btn = QPushButton(icon("search", "white"), "  Pesquisar")
        self.btn.setObjectName("Primary")
        self.btn.clicked.connect(self.run)
        top.addWidget(self.box, 1)
        top.addWidget(self.btn)
        self.root.addLayout(top)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(4)
        self.f_theme, self.f_author, self.f_family, self.f_kind = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        self.f_label, self.f_folder, self.f_entity, self.f_rel = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        self.f_prov = QComboBox()
        self.f_prov.setToolTip("Proveniência do documento: produzido pela equipa, contributo individual, coletivo "
                               "ou institucional, potencialmente relevante, apenas menciona a equipa ou sem evidência.")
        self.f_doc = QLineEdit()
        self.f_doc.setPlaceholderText("Nome ou título do documento")
        self.f_doc.returnPressed.connect(self.run)
        self.f_sort = QComboBox()
        self.f_sort.addItem("Relevância", "relevancia")
        self.f_sort.addItem("Data (mais recentes primeiro)", "data_recente")
        self.f_sort.addItem("Data (mais antigos primeiro)", "data_antiga")
        self.f_sort.currentIndexChanged.connect(lambda: self.results.count() and self.run())
        self.f_from, self.f_to = QLineEdit(), QLineEdit()
        for w in (self.f_from, self.f_to):
            w.setPlaceholderText("AAAA-MM-DD")
            w.setMaximumWidth(130)
        fields = [("Tema", self.f_theme), ("Autor", self.f_author), ("Documento", self.f_doc),
                  ("Tipo de documento", self.f_family), ("Tipo de conteúdo", self.f_kind),
                  ("Classificação", self.f_label), ("Pasta", self.f_folder), ("Entidade", self.f_entity),
                  ("Relevância", self.f_rel), ("Proveniência", self.f_prov), ("Ordenar por", self.f_sort)]
        for i, (lbl, w) in enumerate(fields):
            grid.addWidget(_muted(lbl), (i // 5) * 2, i % 5)
            grid.addWidget(w, (i // 5) * 2 + 1, i % 5)
            w.setMinimumWidth(150)
        row = QHBoxLayout()
        row.addWidget(_muted("Data de"))
        row.addWidget(self.f_from)
        row.addWidget(_muted("até"))
        row.addWidget(self.f_to)
        row.addSpacing(16)
        self.f_inst = QCheckBox("Apenas contributos institucionais GIN")
        self.f_inst.setToolTip("Contributos institucionais identificados (correspondência forte ou provável).")
        self.f_hidden = QCheckBox("Incluir autoria não autorizada ou desconhecida")
        self.f_hidden.setToolTip("Por defeito só são apresentados contributos de autores autorizados e "
                                 "contributos institucionais GIN/DGII-GIN sem autor individual identificado.")
        row.addWidget(self.f_inst)
        row.addSpacing(8)
        row.addWidget(self.f_hidden)
        row.addStretch(1)
        clear = QPushButton("Limpar filtros")
        clear.clicked.connect(self.clear_filters)
        row.addWidget(clear)
        grid.addLayout(row, 6, 0, 1, 5)
        self.root.addLayout(grid)

        srow = QHBoxLayout()
        self.summary = _muted("")
        self.summary.setWordWrap(True)
        srow.addWidget(self.summary, 1)
        self.b_export = QPushButton("Exportar resultados (CSV)")
        self.b_export.setEnabled(False)
        self.b_export.clicked.connect(self.export_csv)
        srow.addWidget(self.b_export)
        self.root.addLayout(srow)
        self.strategy = _muted("")
        self.strategy.setWordWrap(True)
        self.root.addWidget(self.strategy)

        split = QSplitter(Qt.Horizontal)
        self.results = QListWidget()
        self.results.setItemDelegate(ResultDelegate(self.results))
        self.results.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.results.setUniformItemSizes(True)
        self.results.currentItemChanged.connect(self.show_detail)
        self.results.itemDoubleClicked.connect(lambda *_: self.open_detail_window())
        self.docs = QListWidget()
        self.docs.setWordWrap(True)
        self.docs.setSpacing(4)
        self.docs.currentItemChanged.connect(self.show_doc)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.results, "Contributos")
        self.tabs.addTab(self.docs, "Documentos")
        split.addWidget(self.tabs)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.detail = QTextBrowser()
        self.detail.setOpenLinks(False)
        rl.addWidget(self.detail, 1)
        btns, self.actions = action_buttons(self, lambda: self.current)
        self.b_window = QPushButton("Ver detalhe numa janela")
        self.b_window.clicked.connect(self.open_detail_window)
        btns.insertWidget(3, self.b_window)
        self.actions.append(self.b_window)
        for b in self.actions:
            b.setEnabled(False)
        rl.addLayout(btns)
        split.addWidget(right)
        split.setSizes([560, 520])
        self.root.addWidget(split, 1)
        self.current: SearchResult | None = None
        self.detail.setHtml(empty_html())
        self.load_facets()

    # ------------------------------------------------------------------
    def load_facets(self):
        f = facet_values(self.ctx.conn)

        def fill(combo, items, all_label="Todos"):
            cur = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(all_label, None)
            for label, value in items:
                combo.addItem(label, value)
            idx = combo.findData(cur)
            combo.setCurrentIndex(idx if idx >= 0 else 0)
            combo.blockSignals(False)

        counts = dict(f["themes"])
        fill(self.f_theme, [(f"{t['label']} ({counts.get(t['id'], 0)})", t["id"]) for t in self.ctx.taxonomy.themes])
        fill(self.f_author, [(a["name"], a["id"]) for a in self.ctx.authors])
        fill(self.f_family, [(f"{FAMILY_LABELS.get(k, k)} ({n})", k) for k, n in f["families"]])
        fill(self.f_kind, [(f"{KIND_LABELS.get(k, k)} ({n})", k) for k, n in f["kinds"]])
        labels = []
        for k, n in f["labels"]:
            if k == "institucional":
                labels.insert(0, (f"Contributos institucionais ({n})", k))
            elif k.startswith("tipo:"):
                labels.append((f"{DOC_KIND_LABELS.get(k[5:], k[5:])} ({n})", k))
            else:
                labels.append((f"{k} ({n})", k))
        fill(self.f_label, labels, "Todas")
        fill(self.f_folder, [(fo.path, fo.id) for fo in self.ctx.library.folders()], "Todas")
        fill(self.f_entity, [(f"{e} ({n})", e) for e, n in f["entities"]], "Todas")
        fill(self.f_rel, [("Alta (≥ 60)", 60), ("Média ou superior (≥ 30)", 30)], "Qualquer")
        from ..indexing.analysis import PROVENANCES
        fill(self.f_prov, [(p, p) for p in PROVENANCES], "Qualquer")

    def clear_filters(self):
        for c in (self.f_theme, self.f_author, self.f_family, self.f_kind, self.f_label, self.f_folder,
                  self.f_entity, self.f_rel, self.f_prov, self.f_sort):
            c.setCurrentIndex(0)
        for w in (self.f_from, self.f_to, self.f_doc):
            w.clear()
        self.f_hidden.setChecked(False)
        self.f_inst.setChecked(False)

    def apply_request(self, req: dict):
        self.clear_filters()
        self.box.setText(req.get("text", ""))
        if req.get("theme"):
            self.f_theme.setCurrentIndex(max(0, self.f_theme.findData(req["theme"])))
        if req.get("label") == "institucional":
            self.f_inst.setChecked(True)
        elif req.get("label"):
            self.f_label.setCurrentIndex(max(0, self.f_label.findData(req["label"])))
        if req.get("document"):
            self.f_doc.setText(req["document"])
        if req.get("provenance"):
            self.f_prov.setCurrentIndex(max(0, self.f_prov.findData(req["provenance"])))
        self.run()

    def query(self) -> SearchQuery:
        def v(c):
            return [c.currentData()] if c.currentData() is not None else []
        for w in (self.f_from, self.f_to):
            if w.text().strip() and not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", w.text().strip()):
                raise QueryParseError("As datas devem estar no formato AAAA-MM-DD (ou só o ano, AAAA).")
        labels = v(self.f_label)
        if self.f_inst.isChecked():
            labels = labels + ["institucional"] if not labels else labels
        q = SearchQuery(text=self.box.text(), themes=v(self.f_theme), authors=v(self.f_author),
                        families=v(self.f_family), kinds=v(self.f_kind), labels=labels,
                        folder_ids=v(self.f_folder), entities=v(self.f_entity),
                        min_relevance=self.f_rel.currentData() or 0, date_from=self.f_from.text().strip(),
                        date_to=self.f_to.text().strip(), include_hidden=self.f_hidden.isChecked(),
                        document=self.f_doc.text().strip(), sort=self.f_sort.currentData(),
                        provenances=v(self.f_prov))
        if self.f_inst.isChecked() and self.f_label.currentData() not in (None, "institucional"):
            q.labels = [self.f_label.currentData()]
            q.require_institutional = True  # combinação: rótulo escolhido e institucional
        return q

    def run(self):
        try:
            q = self.query()
            res = self.ctx.engine.search(q)
            if getattr(q, "require_institutional", False):
                res = [r for r in res if r.is_institutional]
        except QueryParseError as e:
            warn(self, "Pesquisa", str(e))
            return
        self.results.clear()
        for r in res:
            it = QListWidgetItem()
            it.setData(ROLE, r)
            it.setToolTip(r.paths[0] if r.paths else r.filename)
            self.results.addItem(it)
        self.last_results = res
        n_docs = len({r.document_id for r in res})
        direct = sum(1 for r in res if r.origin == "direto")
        parts = [f"{len(res)} resultado(s) em {n_docs} documento(s)"]
        if len(res) > direct:
            parts.append(f"{direct} diretos e {len(res) - direct} por expansão")
        authors = Counter(r.author_display for r in res if r.visibility == "autorizado")
        if authors:
            parts.append("por autor: " + ", ".join(f"{a} ({n})" for a, n in authors.most_common(5)))
        years = Counter((r.comment_date or r.doc_created or "")[:4] for r in res)
        years.pop("", None)
        if years:
            parts.append("por ano: " + ", ".join(f"{y} ({n})" for y, n in sorted(years.items(), reverse=True)[:6]))
        self.summary.setText(" · ".join(parts) + ("" if res else ". Experimente outros termos, retire filtros ou "
                                                             "inclua conteúdo de autoria não autorizada."))
        strat = getattr(self.ctx.engine, "last_strategy", None) or []
        exp = [s_ for s_ in strat if s_["nivel"] != "direto"]
        self.strategy.setText(
            ("Pesquisa alargada (poucos resultados diretos): " + "; ".join(
                f"{'proximidade temática' if s_['nivel'] == 'proximidade' else 'relação entre temas'}: "
                f"{', '.join(s_.get('termos', [])[:8])}{'…' if len(s_.get('termos', [])) > 8 else ''} "
                f"({s_['documentos']} documento(s))" for s_ in exp)) if exp and q.text.strip() else "")
        self.b_export.setEnabled(bool(res))
        self.docs.clear()
        try:
            hits = self.ctx.engine.search_documents(SearchQuery(**{**q.__dict__, "audit": False})) if q.text.strip() or res else []
        except QueryParseError:
            hits = []
        if getattr(q, "require_institutional", False):
            hits = [h for h in hits if h.is_institutional]
        for h in hits:
            cat = ", ".join(h.categories) or h.classification
            head = ("[expansão] " if h.origin != "direto" else "") + (h.filename or h.title)
            meta = " · ".join(x for x in (cat, ", ".join(h.authors), (h.date or "")[:10]) if x)
            it = QListWidgetItem(f"{head}\n{meta}\n{' '.join(h.reasons[:2])}")
            it.setData(ROLE, h)
            it.setToolTip(h.paths[0] if h.paths else "")
            self.docs.addItem(it)
        self.tabs.setTabText(1, f"Documentos ({len(hits)})")
        self.tabs.setTabText(0, f"Contributos ({len(res)})")
        self.current = None
        self.detail.setHtml(empty_html())
        for b in self.actions:
            b.setEnabled(False)
        if res:
            self.results.setCurrentRow(0)

    def show_detail(self, item, _prev=None):
        if item is None:
            return
        r: SearchResult = item.data(ROLE)
        self.current = r
        for b in self.actions:
            b.setEnabled(bool(r.paths) or b is self.b_window)
        self.detail.setHtml(detail_html(self.ctx, r, self.f_hidden.isChecked()))

    def show_doc(self, item, _prev=None):
        if item is None:
            return
        h = item.data(ROLE)
        self.current = h.best
        for b in self.actions:
            b.setEnabled(bool(h.paths) or b is self.b_window)
        from .common import esc
        head = (f"<p><b>{esc(h.filename)}</b>" + (f" · {esc(h.title)}" if h.title else "") + "</p>"
                + (f"<p><b>Proveniência:</b> {esc(h.provenance)}</p>" if h.provenance else "")
                + (f"<p><b>Categorias:</b> {esc(', '.join(h.categories))}</p>" if h.categories else "")
                + (f"<p><b>Classificação:</b> {esc(h.explanation)}</p>" if h.explanation else "")
                + f"<p><b>Porque aparece:</b> {esc(' '.join(h.reasons))}</p>"
                + (f"<p><b>Secções:</b> {esc(' | '.join(h.sections))}</p>" if h.sections else "")
                + "<hr><p><b>Excerto mais relevante</b></p>")
        self.detail.setHtml(head + detail_html(self.ctx, h.best, self.f_hidden.isChecked()))

    def export_csv(self):
        from PySide6.QtWidgets import QFileDialog
        from ..services.sync_folders import warning_for_export
        from ..services.theme_sheet import results_to_csv
        path, _ = QFileDialog.getSaveFileName(self, "Exportar resultados", "resultados_knowledge_hub.csv", "CSV (*.csv)")
        if path:
            n = results_to_csv(getattr(self, "last_results", []), path)
            from .common import info
            total = len(getattr(self, "last_results", []))
            info(self, "Exportar", f"{n} resultado(s) exportado(s) para:\n{path}\n\nAs exportações só incluem "
                                   "contributos de autores autorizados e documentos institucionais"
                                   + (f" ({total - n} resultado(s) de autoria não autorizada ou desconhecida "
                                      "não foram exportados)." if total > n else ".")
                                   + (f"\n\nAtenção: {w}" if (w := warning_for_export(path)) else ""))

    def open_detail_window(self):
        if self.current is not None:
            DetailDialog(self.ctx, self.current, self.f_hidden.isChecked(), self).exec()

    def refresh(self):
        self.load_facets()
