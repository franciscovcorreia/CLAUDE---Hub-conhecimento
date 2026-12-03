"""Fichas temáticas: definição, sinónimos, contributos, documentos, autores, evolução anual e referências."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QPushButton, QSplitter, QTextBrowser, QVBoxLayout, QWidget)

from ..services.theme_sheet import build_theme_sheet, sheet_to_html
from .charts import BarChart
from ..services.sync_folders import warning_for_export
from .common import AppContext, Page, esc, fmt_date, info
from .detail import ROLE, DetailDialog, ResultDelegate


class SheetsPage(Page):
    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Fichas temáticas",
                         "Síntese do que a biblioteca contém sobre cada tema, apenas com conteúdo visível pelas regras "
                         "de autoria. A frequência de documentos não representa uma posição institucional.")
        top = QHBoxLayout()
        self.theme = QComboBox()
        self.theme.setMinimumWidth(320)
        self.theme.currentIndexChanged.connect(self.load)
        b_exp = QPushButton("Exportar ficha (HTML)")
        b_exp.clicked.connect(self.export)
        top.addWidget(QLabel("Tema:"))
        top.addWidget(self.theme)
        top.addWidget(b_exp)
        top.addStretch(1)
        self.root.addLayout(top)
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.info = QTextBrowser()
        ll.addWidget(self.info, 3)
        self.years = BarChart(horizontal=False, empty_text="Sem contributos datados")
        self.years.setMinimumHeight(150)
        ll.addWidget(self.years, 1)
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        lab = QLabel("Contributos históricos (duplo clique para o detalhe)")
        lab.setObjectName("SectionTitle")
        rl.addWidget(lab)
        self.list = QListWidget()
        self.list.setItemDelegate(ResultDelegate(self.list))
        self.list.setUniformItemSizes(True)
        self.list.itemDoubleClicked.connect(lambda it: DetailDialog(self.ctx, it.data(ROLE), False, self).exec())
        rl.addWidget(self.list, 1)
        split.addWidget(right)
        split.setSizes([520, 600])
        self.root.addWidget(split, 1)
        self.sheet = None

    def refresh(self):
        cur = self.theme.currentData()
        self.theme.blockSignals(True)
        self.theme.clear()
        for t in self.ctx.taxonomy.themes:
            self.theme.addItem(t["label"], t["id"])
        idx = self.theme.findData(cur)
        self.theme.setCurrentIndex(idx if idx >= 0 else 0)
        self.theme.blockSignals(False)
        self.load()

    def load(self):
        tid = self.theme.currentData()
        if not tid:
            return
        s = build_theme_sheet(self.ctx.engine, tid)
        self.sheet = s

        def lst(items):
            return "<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>" if items else "<p>—</p>"

        self.info.setHtml(
            f"<h2>{esc(s.label)}</h2><p><i>{esc(s.notice)}</i></p>"
            f"<p><b>Definição:</b> {esc(s.definition) or '—'}</p>"
            f"<p><b>Sinónimos e conceitos</b></p>{lst(esc('; '.join(c)) for c in s.concepts)}"
            f"<p><b>Temas relacionados:</b> {esc(', '.join(s.related_themes)) or '—'}</p>"
            f"<p><b>Autores autorizados</b></p>{lst(f'{esc(a)} ({n})' for a, n in s.authors)}"
            f"<p><b>Contributos institucionais GIN</b></p>{lst(f'{esc(d.filename)} · {esc(d.classification)}' for d in s.institutional)}"
            f"<p><b>Documentos associados ({len(s.documents)})</b></p>"
            f"{lst(f'{esc(d.filename)} ({d.count} excerto(s), {esc(fmt_date(d.date)[:10])})' for d in s.documents[:25])}"
            f"<p><b>Referências cruzadas</b></p>{lst(f'{esc(r)} ({n})' for r, n in s.references)}"
            f"<p><b>Últimas atualizações</b></p>"
            f"{lst(f'{esc(fmt_date(r.comment_date or r.doc_created)[:10])} · {esc(r.author_display)} · {esc(r.filename)}' for r in s.latest)}")
        self.years.set_data([(y, n, y) for y, n in s.years])
        self.list.clear()
        for r in s.contributions[:300]:
            it = QListWidgetItem()
            it.setData(ROLE, r)
            self.list.addItem(it)

    def export(self):
        if self.sheet is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Exportar ficha temática",
                                              f"ficha_{self.sheet.theme_id}.html", "HTML (*.html)")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(sheet_to_html(self.sheet))
            w = warning_for_export(path)
            info(self, "Ficha temática", f"Ficha exportada para:\n{path}" + (f"\n\nAtenção: {w}" if w else ""))
