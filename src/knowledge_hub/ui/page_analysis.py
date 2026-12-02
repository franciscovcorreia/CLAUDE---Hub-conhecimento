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
                         "Escolha um documento sobre qualquer assunto (por exemplo, um texto recebido ou um rascunho). É lido apenas "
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
        self.b_index = QPushButton("Acrescentar à biblioteca e indexar…")
        self.b_index.setToolTip("O documento só é indexado de forma permanente com a sua autorização.")
        self.b_index.setEnabled(False)
        self.b_index.clicked.connect(self.index_document)
        top.addWidget(self.b_index)
        self.root.addLayout(top)
        split = QSplitter(Qt.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.summary = QTextBrowser()
        self.summary.setMaximumHeight(340)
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
                                     ExtractContext.from_settings(self.ctx.config.settings, self.ctx.config.tmp_dir))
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
        comp = ""
        for label, mine, hist in a.comparisons[:4]:
            m = "".join(f"<li>{esc(x[:300])}</li>" for x in mine) or "<li>—</li>"
            h = "".join(f"<li>{esc(r.quote[:300])}<br><small>{esc(r.author_display)} · "
                        f"{esc((r.comment_date or r.doc_created)[:10])} · {esc(r.filename)}</small></li>" for r in hist) \
                or "<li>Sem contributos históricos visíveis.</li>"
            comp += f"<p><b>{esc(label)}</b></p><p>No documento novo:</p><ul>{m}</ul><p>Contributos históricos:</p><ul>{h}</ul>"
        div = "".join(f"<li>Formulação histórica com indício de <b>{esc(st)}</b> (o documento novo indica {esc(new)}): "
                      f"«{esc(r.quote[:250])}» · {esc(r.author_display)} · {esc(r.filename)}</li>"
                      for r, st, new in a.divergences)
        self.summary.setHtml(
            f"<p><b>{esc(a.title)}</b> · {a.words} palavras" + (f" · autor nos metadados: {esc(a.author)}" if a.author else "") +
            f"</p><p><b>Classificação:</b> {esc(cls)}</p><p><b>Temas encontrados</b></p><ul>{themes}</ul>"
            f"<p><b>Entidades:</b> {esc(', '.join(a.entities)) or '—'}</p>"
            f"<p><b>Termos usados na procura:</b> {esc(', '.join(a.key_terms)) or '—'}</p>"
            + (f"<p style='color:#8A4B00'>{esc(' '.join(a.notes))}</p>" if a.notes else "")
            + f"<p><b>Documentos relacionados ({len(a.documents)})</b></p><ul>"
            + "".join(f"<li>{esc(h.filename)} · {esc(', '.join(h.categories) or h.classification)}</li>"
                      for h in a.documents[:10]) + "</ul>"
            + f"<p><b>Comentários e alterações de autores autorizados:</b> {len(a.comments)}</p>"
            + (f"<p><b>Autores:</b> {esc(', '.join(f'{x} ({n})' for x, n in a.authors))}</p>" if a.authors else "")
            + (f"<h3>Comparação de contextos</h3>{comp}" if comp else "")
            + (f"<h3>Possíveis divergências (a verificar)</h3><p><i>Indícios automáticos baseados em expressões "
               f"de concordância ou discordância; não são conclusões.</i></p><ul>{div}</ul>" if div else ""))
        self.b_index.setEnabled(True)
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

    def index_document(self):
        from .common import ask
        a = getattr(self, "last", None)
        if a is None:
            return
        if not ask(self, "Indexar documento", f"Acrescentar este documento à biblioteca de forma permanente?\n\n{a.path}"
                                              "\n\nO ficheiro original não é alterado nem copiado."):
            return
        fid = self.ctx.library.add_file(a.path)
        self.ctx.navigate.emit("biblioteca")
        self.window().pages["biblioteca"].start(folder_ids=[fid])

    def show_detail(self, item, _prev=None):
        if item is None:
            return
        self.current = item.data(ROLE)
        self.detail.setHtml(detail_html(self.ctx, self.current))

