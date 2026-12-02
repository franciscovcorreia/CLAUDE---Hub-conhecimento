"""Página de pesquisa: caixa central, filtros combináveis, resultados e detalhe rastreável."""
from __future__ import annotations

import re

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QAbstractTextDocumentLayout, QColor, QFont, QPalette, QTextDocument
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPushButton, QSplitter, QStyle, QStyledItemDelegate,
                               QTextBrowser, QVBoxLayout, QWidget)

from ..core.classify import DOC_KIND_LABELS
from ..core.models import FAMILY_LABELS, KIND_LABELS
from ..search.engine import QueryParseError, SearchQuery, SearchResult, facet_values
from .common import AppContext, Page, esc, fmt_date, warn
from .icons import icon
from .osutils import open_path, reveal_in_folder
from .theme import COLORS

ROLE = Qt.UserRole + 1


def _hl(text: str) -> str:
    t = esc(text)
    return re.sub(r"«(.*?)»", lambda m: f"<span style='background:{COLORS['highlight']};font-weight:600'>{m.group(1)}</span>", t)


class ResultDelegate(QStyledItemDelegate):
    """Cartão de resultado: documento, excerto com termos realçados e referência."""
    H = 112

    def paint(self, painter, option, index):
        res: SearchResult = index.data(ROLE)
        if res is None:
            return super().paint(painter, option, index)
        painter.save()
        r = option.rect.adjusted(6, 4, -6, -4)
        selected = option.state & QStyle.State_Selected
        painter.setPen(QColor(COLORS["primary"] if selected else COLORS["border"]))
        painter.setBrush(QColor(COLORS["primary_soft"] if selected else COLORS["surface"]))
        painter.drawRoundedRect(r, 8, 8)
        x = r.left() + 14
        w = r.width() - 28
        # linha 1: tipo + documento
        badge_color = COLORS["inst"] if res.visibility == "institucional" else COLORS["primary"]
        f = QFont(option.font)
        f.setBold(True)
        painter.setFont(f)
        painter.setPen(QColor(badge_color))
        kind = res.kind_label.upper() if len(res.kind_label) < 28 else res.kind_label
        painter.drawText(QRect(x, r.top() + 8, w, 20), Qt.AlignLeft | Qt.AlignVCenter, kind)
        kw = painter.fontMetrics().horizontalAdvance(kind) + 14
        f.setBold(False)
        painter.setFont(f)
        painter.setPen(QColor(COLORS["text"]))
        name = res.filename + (f"  ·  {res.classification}" if res.classification else "")
        painter.drawText(QRect(x + kw, r.top() + 8, w - kw, 20), Qt.AlignLeft | Qt.AlignVCenter,
                         painter.fontMetrics().elidedText(name, Qt.ElideMiddle, w - kw))
        # linha 2: excerto com realce
        doc = QTextDocument()
        doc.setDefaultFont(option.font)
        doc.setTextWidth(w)
        snip = res.snippet.replace("\n", " ")
        if len(snip) > 260:
            snip = snip[:260] + " …"
        doc.setHtml(f"<div style='color:{COLORS['text']}'>{_hl(snip)}</div>")
        painter.save()
        painter.translate(x - 4, r.top() + 30)
        clip = QRect(0, 0, w + 4, 46)
        painter.setClipRect(clip)
        ctx = QAbstractTextDocumentLayout.PaintContext()
        ctx.clip = clip
        ctx.palette.setColor(QPalette.Text, QColor(COLORS["text"]))
        doc.documentLayout().draw(painter, ctx)
        painter.restore()
        # linha 3: autor, data, localização
        painter.setPen(QColor(COLORS["muted"]))
        date = fmt_date(res.comment_date or res.doc_created or res.doc_modified)
        meta = "  ·  ".join(x for x in (res.author_display, date, res.location) if x)
        painter.drawText(QRect(x, r.bottom() - 26, w, 20), Qt.AlignLeft | Qt.AlignVCenter,
                         painter.fontMetrics().elidedText(meta, Qt.ElideRight, w))
        painter.restore()

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), self.H)


class SearchPage(Page):
    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Pesquisa",
                         "Pesquise contributos, comentários e alterações. Use aspas para frases exatas, "
                         "OU para alternativas e um hífen para excluir (ex.: -rascunho).")
        top = QHBoxLayout()
        self.box = QLineEdit()
        self.box.setObjectName("SearchBox")
        self.box.setPlaceholderText("Ex.: direitos de utilização de frequências, data centres, \"sandboxes de IA\"")
        self.box.setClearButtonEnabled(True)
        self.box.returnPressed.connect(self.run)
        self.btn = QPushButton(icon("search", "white"), "  Pesquisar")
        self.btn.setObjectName("Primary")
        self.btn.clicked.connect(self.run)
        top.addWidget(self.box, 1)
        top.addWidget(self.btn)
        self.root.addLayout(top)

        # filtros
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        self.f_theme = QComboBox()
        self.f_author = QComboBox()
        self.f_family = QComboBox()
        self.f_kind = QComboBox()
        self.f_label = QComboBox()
        self.f_folder = QComboBox()
        self.f_entity = QComboBox()
        self.f_rel = QComboBox()
        self.f_from = QLineEdit()
        self.f_from.setPlaceholderText("AAAA-MM-DD")
        self.f_to = QLineEdit()
        self.f_to.setPlaceholderText("AAAA-MM-DD")
        for w in (self.f_from, self.f_to):
            w.setMaximumWidth(130)
        combos = [("Tema", self.f_theme), ("Autor", self.f_author), ("Tipo de documento", self.f_family),
                  ("Tipo de conteúdo", self.f_kind), ("Classificação", self.f_label), ("Pasta", self.f_folder),
                  ("Entidade", self.f_entity), ("Relevância", self.f_rel)]
        for i, (lbl, w) in enumerate(combos):
            l = QLabel(lbl)
            l.setObjectName("Muted")
            grid.addWidget(l, (i // 4) * 2, i % 4)
            grid.addWidget(w, (i // 4) * 2 + 1, i % 4)
            w.setMinimumWidth(170)
        dates = QHBoxLayout()
        dl = QLabel("Data de")
        dl.setObjectName("Muted")
        dates.addWidget(dl)
        dates.addWidget(self.f_from)
        al = QLabel("até")
        al.setObjectName("Muted")
        dates.addWidget(al)
        dates.addWidget(self.f_to)
        self.f_hidden = QCheckBox("Incluir conteúdo de autoria não autorizada ou desconhecida")
        self.f_hidden.setToolTip("Por defeito só são apresentados contributos de autores autorizados e "
                                 "documentos institucionais GIM/GIN/CIG.")
        dates.addSpacing(16)
        dates.addWidget(self.f_hidden)
        dates.addStretch(1)
        clear = QPushButton("Limpar filtros")
        clear.clicked.connect(self.clear_filters)
        dates.addWidget(clear)
        grid.addLayout(dates, 4, 0, 1, 4)
        self.root.addLayout(grid)

        self.summary = QLabel("")
        self.summary.setObjectName("Muted")
        self.root.addWidget(self.summary)

        split = QSplitter(Qt.Horizontal)
        self.results = QListWidget()
        self.results.setItemDelegate(ResultDelegate(self.results))
        self.results.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.results.setUniformItemSizes(True)
        self.results.currentItemChanged.connect(self.show_detail)
        self.results.itemDoubleClicked.connect(lambda *_: self.open_doc())
        split.addWidget(self.results)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        self.detail = QTextBrowser()
        self.detail.setOpenExternalLinks(False)
        self.detail.setOpenLinks(False)
        rl.addWidget(self.detail, 1)
        btns = QHBoxLayout()
        self.b_open = QPushButton(icon("open"), " Abrir documento")
        self.b_open.setObjectName("Primary")
        self.b_open.setIcon(icon("open", "white"))
        self.b_open.clicked.connect(self.open_doc)
        self.b_folder = QPushButton(icon("folder"), " Abrir pasta")
        self.b_folder.clicked.connect(self.open_folder)
        self.b_copy = QPushButton(icon("copy"), " Copiar citação com referência")
        self.b_copy.clicked.connect(self.copy_quote)
        for b in (self.b_open, self.b_folder, self.b_copy):
            b.setEnabled(False)
            btns.addWidget(b)
        btns.addStretch(1)
        rl.addLayout(btns)
        split.addWidget(right)
        split.setSizes([560, 520])
        self.root.addWidget(split, 1)
        self.current: SearchResult | None = None
        self.detail.setHtml(self._empty_html())
        self.load_facets()

    # ------------------------------------------------------------------
    def _empty_html(self) -> str:
        return (f"<div style='color:{COLORS['muted']};padding:20px'>"
                "<p style='font-size:13pt'>Selecione um resultado para ver a citação original, o autor, as datas, "
                "a localização exata e a justificação da relevância.</p></div>")

    def load_facets(self):
        conn = self.ctx.conn
        f = facet_values(conn)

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

    def clear_filters(self):
        for c in (self.f_theme, self.f_author, self.f_family, self.f_kind, self.f_label, self.f_folder,
                  self.f_entity, self.f_rel):
            c.setCurrentIndex(0)
        self.f_from.clear()
        self.f_to.clear()
        self.f_hidden.setChecked(False)

    def apply_request(self, req: dict):
        self.clear_filters()
        self.box.setText(req.get("text", ""))
        if req.get("theme"):
            self.f_theme.setCurrentIndex(max(0, self.f_theme.findData(req["theme"])))
        if req.get("label"):
            self.f_label.setCurrentIndex(max(0, self.f_label.findData(req["label"])))
        self.run()

    def query(self) -> SearchQuery:
        def v(c):
            return [c.currentData()] if c.currentData() is not None else []
        for w in (self.f_from, self.f_to):
            if w.text().strip() and not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", w.text().strip()):
                raise QueryParseError("As datas devem estar no formato AAAA-MM-DD.")
        return SearchQuery(text=self.box.text(), themes=v(self.f_theme), authors=v(self.f_author),
                           families=v(self.f_family), kinds=v(self.f_kind), labels=v(self.f_label),
                           folder_ids=v(self.f_folder), entities=v(self.f_entity),
                           min_relevance=self.f_rel.currentData() or 0, date_from=self.f_from.text().strip(),
                           date_to=self.f_to.text().strip(), include_hidden=self.f_hidden.isChecked())

    def run(self):
        try:
            q = self.query()
            res = self.ctx.engine.search(q)
        except QueryParseError as e:
            warn(self, "Pesquisa", str(e))
            return
        self.results.clear()
        for r in res:
            it = QListWidgetItem()
            it.setData(ROLE, r)
            it.setToolTip(r.paths[0] if r.paths else r.filename)
            self.results.addItem(it)
        n_docs = len({r.document_id for r in res})
        self.summary.setText(f"{len(res)} resultado(s) em {n_docs} documento(s)" +
                             ("" if res else ". Experimente outros termos, retire filtros ou inclua conteúdo de "
                                             "autoria não autorizada."))
        self.current = None
        self.detail.setHtml(self._empty_html())
        for b in (self.b_open, self.b_folder, self.b_copy):
            b.setEnabled(False)
        if res:
            self.results.setCurrentRow(0)

    # ------------------------------------------------------------------
    def show_detail(self, item, _prev=None):
        if item is None:
            return
        r: SearchResult = item.data(ROLE)
        self.current = r
        for b in (self.b_open, self.b_folder, self.b_copy):
            b.setEnabled(bool(r.paths))
        c = COLORS
        rows = []

        def row(k, v):
            if v not in (None, "", []):
                rows.append(f"<tr><td style='color:{c['muted']};padding:3px 12px 3px 0;vertical-align:top;white-space:nowrap'>{esc(k)}</td>"
                            f"<td style='padding:3px 0'>{v}</td></tr>")

        row("Autor", esc(r.author_display) + (f" <span style='color:{c['muted']}'>({esc(r.author_method)})</span>"
                                               if r.author_status == "autorizado" else ""))
        row("Tipo de autoria", esc(r.author_role_label))
        if r.author_role == "autor_comentario":
            row("Data do comentário", esc(fmt_date(r.comment_date)) or "não registada")
        elif r.author_role == "autor_alteracao":
            row("Data da alteração", esc(fmt_date(r.comment_date)) or "não registada")
        elif r.author_role == "remetente":
            row("Data da mensagem", esc(fmt_date(r.comment_date)))
        row("Data do documento", esc(fmt_date(r.doc_created)))
        row("Última modificação (metadados)", esc(fmt_date(r.doc_modified)))
        row("Data do ficheiro", esc(fmt_date(r.file_mtime)))
        row("Documento", f"<b>{esc(r.filename)}</b>" + (f"<br>{esc(r.title)}" if r.title and r.title != r.filename else ""))
        row("Tipo de documento", esc(r.family_label))
        row("Tipo de conteúdo", esc(r.kind_label))
        row("Localização interna", esc(r.location))
        if r.page:
            row("Página", (f"≈ {r.page} (paginação registada pelo Word; aproximada)" if r.page_approx else str(r.page)))
        row("Secção", esc(r.section))
        if r.slide:
            row("Diapositivo", str(r.slide))
        if r.sheet:
            row("Folha / célula", f"{esc(r.sheet)} / {esc(r.cell)}")
        if r.attachment_of:
            row("Anexo da mensagem", esc(r.attachment_of))
        row("Caminho completo", "<br>".join(esc(p) for p in r.paths) or "—")
        if r.duplicate_paths or r.duplicates:
            row("Também presente em", "<br>".join(esc(p) for p in r.duplicate_paths) or f"{r.duplicates} outro(s) local(is)")
        row("Classificação documental", esc(r.classification) + (f" (confiança {esc(r.class_confidence)})" if r.class_confidence else ""))
        row("Temas", ", ".join(esc(t[1]) for t in r.themes))
        row("Entidades", ", ".join(esc(e) for e in r.entities))
        row("Relevância temática", f"{esc(r.relevance_label)} ({r.relevance}/100)")
        if r.extra.get("para"):
            row("Destinatários", esc(r.extra.get("para")))

        anchor = ""
        if r.anchor_text:
            anchor = (f"<p style='color:{c['muted']};margin:8px 0 2px'>Texto comentado ou realçado:</p>"
                      f"<div style='background:#F3F5F8;padding:8px;border-radius:6px'>{esc(r.anchor_text)}</div>")
        thread = ""
        if r.kind in ("comentario", "resposta", "anotacao_pdf", "nota_celula"):
            items = self.ctx.engine.thread(r.segment_id)
            if len(items) > 1:
                lis = []
                for t in items:
                    who = t["author_raw"] if t["visibility"] != "oculto" or self.f_hidden.isChecked() else "(autor oculto)"
                    lis.append(f"<li><b>{esc(who)}</b> <span style='color:{c['muted']}'>{esc(fmt_date(t['date']))}</span>: "
                               f"{esc(t['text']) if t['visibility'] != 'oculto' or self.f_hidden.isChecked() else '<i>conteúdo oculto</i>'}</li>")
                thread = f"<p style='font-weight:600;margin-top:12px'>Conversa do comentário</p><ul>{''.join(lis)}</ul>"
        context = ""
        ctx_rows = self.ctx.engine.context(r.segment_id, 1)
        if ctx_rows and r.kind in ("corpo", "tabela", "diapositivo", "celula", "email_corpo", "pagina_ocr"):
            parts = []
            for t in ctx_rows:
                style = "font-weight:600" if t["id"] == r.segment_id else f"color:{c['muted']}"
                if t["visibility"] == "oculto" and not self.f_hidden.isChecked() and t["id"] != r.segment_id:
                    continue
                parts.append(f"<p style='{style}'>{esc(t['text'][:600])}</p>")
            context = f"<p style='font-weight:600;margin-top:12px'>Contexto original</p>{''.join(parts)}"
        just = "".join(f"<li>{esc(j)}</li>" for j in r.justification)
        border = c["inst"] if r.visibility == "institucional" else c["primary"]
        self.detail.setHtml(f"""
            <div style='padding:4px 8px'>
            <p style='color:{border};font-weight:600;margin:0'>{esc(r.kind_label)}</p>
            <blockquote style='margin:8px 0;padding:10px 14px;border-left:4px solid {border};background:#F7F9FC;font-size:12pt'>
              {esc(r.quote).replace(chr(10), '<br>')}</blockquote>
            {anchor}
            <table style='margin-top:10px'>{''.join(rows)}</table>
            <p style='font-weight:600;margin-top:12px'>Porque é relevante</p><ul>{just}</ul>
            {thread}{context}
            </div>""")

    def open_doc(self):
        if self.current and self.current.paths:
            path = self.current.attachment_of or self.current.paths[0]
            try:
                open_path(path)
            except (OSError, FileNotFoundError) as e:
                warn(self, "Abrir documento", str(e))

    def open_folder(self):
        if self.current and self.current.paths:
            try:
                reveal_in_folder(self.current.paths[0])
            except (OSError, FileNotFoundError) as e:
                warn(self, "Abrir pasta", str(e))

    def copy_quote(self):
        r = self.current
        if not r:
            return
        ref = [f"«{r.quote}»", f"Autor: {r.author_display} ({r.author_role_label})"]
        if r.comment_date:
            ref.append(f"Data: {fmt_date(r.comment_date)}")
        ref.append(f"Documento: {r.filename}")
        if r.location:
            ref.append(f"Localização: {r.location}")
        if r.paths:
            ref.append(f"Caminho: {r.paths[0]}")
        QApplication.clipboard().setText("\n".join(ref))

    def refresh(self):
        self.load_facets()
