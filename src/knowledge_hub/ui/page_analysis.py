"""Análise de documentos novos: ler um documento localmente e procurar contributos históricos relacionados."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QPushButton, QSplitter, QTextBrowser, QVBoxLayout, QWidget)

from ..core.classify import CONFIDENCE_LABELS, Classifier
from ..core.models import ExtractionError
from ..extractors import SUPPORTED_EXTENSIONS, ExtractContext
from ..services.related import analyse_new_document
from .common import AppContext, Page, esc, warn
from .detail import ROLE, DetailDialog, ResultDelegate, action_buttons, detail_html
from .icons import icon


class AnalysisPage(Page):
    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Análise de documentos novos",
                         "Escolha um documento recebido (por exemplo, uma nova consulta pública). Ele é lido apenas "
                         "neste computador, não é acrescentado à biblioteca, e são apresentados os contributos "
                         "históricos da equipa sobre os mesmos temas.")
        b = QPushButton(icon("file", "white"), "  Escolher documento…")
        b.setObjectName("Primary")
        b.clicked.connect(self.choose)
        self.file_label = QLabel("Nenhum documento selecionado.")
        self.file_label.setObjectName("Muted")
        top = QHBoxLayout()
        top.addWidget(b)
        top.addWidget(self.file_label, 1)
        self.root.addLayout(top)
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.summary = QTextBrowser()
        self.summary.setMaximumHeight(260)
        ll.addWidget(self.summary)
        lab = QLabel("Contributos históricos relacionados")
        lab.setObjectName("SectionTitle")
        ll.addWidget(lab)
        self.results = QListWidget()
        self.results.setItemDelegate(ResultDelegate(self.results))
        self.results.setUniformItemSizes(True)
        self.results.currentItemChanged.connect(self.show_detail)
        self.results.itemDoubleClicked.connect(lambda *_: self.current and DetailDialog(self.ctx, self.current, False, self).exec())
        ll.addWidget(self.results, 1)
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.detail = QTextBrowser()
        rl.addWidget(self.detail, 1)
        btns, self.actions = action_buttons(self, lambda: self.current)
        rl.addLayout(btns)
        split.addWidget(right)
        split.setSizes([560, 520])
        self.root.addWidget(split, 1)
        self.current = None
        self.summary.setHtml("<p style='color:#56616F'>O resumo do documento analisado aparece aqui.</p>")

    def choose(self):
        exts = " ".join(f"*{e}" for e in sorted(SUPPORTED_EXTENSIONS) if e not in (".pst", ".ost"))
        path, _ = QFileDialog.getOpenFileName(self, "Documento a analisar", "", f"Documentos ({exts})")
        if path:
            self.analyse(path)

    def analyse(self, path: str):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            a = analyse_new_document(path, self.ctx.engine, self.ctx.taxonomy,
                                     Classifier(self.ctx.config.load_patterns()),
                                     ExtractContext.from_settings(self.ctx.config.settings))
        except ExtractionError as e:
            warn(self, "Análise", f"Não foi possível ler o documento:\n{e}")
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.file_label.setText(path)
        c = a.classification
        cls = c.summary or "sem indicação de contributo institucional"
        if c.confidence:
            cls += f" ({CONFIDENCE_LABELS.get(c.confidence, c.confidence)})"
        themes = "".join(f"<li><b>{esc(t[1])}</b>: {esc(', '.join(t[2]))}</li>" for t in a.themes) or "<li>Nenhum tema da taxonomia.</li>"
        self.summary.setHtml(
            f"<p><b>{esc(a.title)}</b> · {a.words} palavras" + (f" · autor nos metadados: {esc(a.author)}" if a.author else "") +
            f"</p><p><b>Classificação:</b> {esc(cls)}</p><p><b>Temas encontrados</b></p><ul>{themes}</ul>"
            f"<p><b>Entidades:</b> {esc(', '.join(a.entities)) or '—'}</p>"
            f"<p><b>Termos usados na procura:</b> {esc(', '.join(a.key_terms)) or '—'}</p>"
            + (f"<p style='color:#8A4B00'>{esc(' '.join(a.notes))}</p>" if a.notes else ""))
        self.results.clear()
        for r in a.related:
            it = QListWidgetItem()
            it.setData(ROLE, r)
            self.results.addItem(it)
        self.detail.setHtml("<p style='color:#56616F'>" + (
            f"{len(a.related)} contributo(s) relacionado(s). Selecione um para ver o detalhe."
            if a.related else "Não foram encontrados contributos relacionados na biblioteca.") + "</p>")
        if a.related:
            self.results.setCurrentRow(0)
        self.last = a

    def show_detail(self, item, _prev=None):
        if item is None:
            return
        self.current = item.data(ROLE)
        self.detail.setHtml(detail_html(self.ctx, self.current))

