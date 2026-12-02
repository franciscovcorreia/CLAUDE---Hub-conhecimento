"""Detalhe do contributo (painel e janela própria): citação, autoria, datas, localização e justificação."""
from __future__ import annotations

import re

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QAbstractTextDocumentLayout, QColor, QFont, QPalette, QTextDocument
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QPushButton, QStyle, QStyledItemDelegate,
                               QTextBrowser, QVBoxLayout)

from ..search.engine import SearchResult
from .common import AppContext, esc, fmt_date, warn
from .icons import icon
from .osutils import open_path, reveal_in_folder
from .theme import COLORS

ROLE = Qt.UserRole + 1


def highlight(text: str) -> str:
    t = esc(text)
    return re.sub(r"«(.*?)»", lambda m: f"<span style='background:{COLORS['highlight']};font-weight:600'>{m.group(1)}</span>", t)


class ResultDelegate(QStyledItemDelegate):
    """Cartão de resultado: tipo, documento, excerto com termos realçados e referência."""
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
        badge_color = COLORS["inst"] if res.visibility == "institucional" else COLORS["primary"]
        f = QFont(option.font)
        f.setBold(True)
        painter.setFont(f)
        painter.setPen(QColor(badge_color))
        kind = res.kind_label.upper() if len(res.kind_label) < 28 else res.kind_label
        if res.origin != "direto":
            kind = "EXPANSÃO · " + kind
            painter.setPen(QColor(COLORS["warning"]))
        painter.drawText(QRect(x, r.top() + 8, w, 20), Qt.AlignLeft | Qt.AlignVCenter, kind)
        kw = painter.fontMetrics().horizontalAdvance(kind) + 14
        f.setBold(False)
        painter.setFont(f)
        painter.setPen(QColor(COLORS["text"]))
        name = res.filename + (f"  ·  {res.classification}" if res.classification else "")
        painter.drawText(QRect(x + kw, r.top() + 8, w - kw, 20), Qt.AlignLeft | Qt.AlignVCenter,
                         painter.fontMetrics().elidedText(name, Qt.ElideMiddle, w - kw))
        doc = QTextDocument()
        doc.setDefaultFont(option.font)
        doc.setTextWidth(w)
        snip = res.snippet.replace("\n", " ")
        if len(snip) > 260:
            snip = snip[:260] + " …"
        doc.setHtml(f"<div style='color:{COLORS['text']}'>{highlight(snip)}</div>")
        painter.save()
        painter.translate(x - 4, r.top() + 30)
        clip = QRect(0, 0, w + 4, 46)
        painter.setClipRect(clip)
        ctx = QAbstractTextDocumentLayout.PaintContext()
        ctx.clip = clip
        ctx.palette.setColor(QPalette.Text, QColor(COLORS["text"]))
        doc.documentLayout().draw(painter, ctx)
        painter.restore()
        painter.setPen(QColor(COLORS["muted"]))
        date = fmt_date(res.comment_date or res.doc_created or res.doc_modified)
        meta = "  ·  ".join(x for x in (res.author_display, date, res.location) if x)
        painter.drawText(QRect(x, r.bottom() - 26, w, 20), Qt.AlignLeft | Qt.AlignVCenter,
                         painter.fontMetrics().elidedText(meta, Qt.ElideRight, w))
        painter.restore()

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), self.H)


def empty_html() -> str:
    return (f"<div style='color:{COLORS['muted']};padding:20px'>"
            "<p style='font-size:13pt'>Selecione um resultado para ver a citação original, o autor, as datas, "
            "a localização exata e a justificação da relevância.</p></div>")


def detail_html(ctx: AppContext, r: SearchResult, show_hidden: bool = False) -> str:
    c = COLORS
    rows = []

    def row(k, v):
        if v not in (None, "", []):
            rows.append(f"<tr><td style='color:{c['muted']};padding:3px 12px 3px 0;vertical-align:top;white-space:nowrap'>{esc(k)}</td>"
                        f"<td style='padding:3px 0'>{v}</td></tr>")

    row("Autor identificado", esc(r.author_display) + (f" <span style='color:{c['muted']}'>({esc(r.author_method)})</span>"
                                                       if r.author_status == "autorizado" else ""))
    row("Tipo de autoria", esc(r.author_role_label))
    if r.author_role == "autor_comentario":
        row("Data do comentário", esc(fmt_date(r.comment_date)) or "não registada")
    elif r.author_role == "autor_alteracao":
        row("Data da alteração", esc(fmt_date(r.comment_date)) or "não registada")
    elif r.author_role == "remetente":
        row("Data da mensagem", esc(fmt_date(r.comment_date)))
    row("Data do documento", esc(fmt_date(r.doc_created)) or "não registada nos metadados")
    row("Última modificação (metadados)", esc(fmt_date(r.doc_modified)))
    row("Data do ficheiro", esc(fmt_date(r.file_mtime)))
    row("Nome do documento", f"<b>{esc(r.filename)}</b>" + (f"<br>{esc(r.title)}" if r.title and r.title != r.filename else ""))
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
    if r.extra.get("formula"):
        row("Fórmula", esc(r.extra["formula"]))
    if r.attachment_of:
        row("Anexo da mensagem", esc(r.attachment_of))
    row("Caminho completo", "<br>".join(esc(p) for p in r.paths) or "—")
    if r.duplicate_paths or r.duplicates:
        row("Também presente em", "<br>".join(esc(p) for p in r.duplicate_paths) or f"{r.duplicates} outro(s) local(is)")
    from ..core.classify import CONFIDENCE_LABELS
    row("Classificação documental", esc(r.classification) +
        (f" ({esc(CONFIDENCE_LABELS.get(r.class_confidence, r.class_confidence))})" if r.class_confidence else ""))
    row("Proveniência do documento", esc(r.provenance))
    row("Temas", ", ".join(esc(t[1]) for t in r.themes))
    row("Entidades", ", ".join(esc(e) for e in r.entities))
    row("Relevância temática", f"{esc(r.relevance_label)} ({r.relevance}/100)")
    if r.extra.get("para"):
        row("Destinatários", esc(r.extra.get("para")))

    anchor = ""
    if r.anchor_text:
        anchor = (f"<p style='color:{c['muted']};margin:8px 0 2px'>Texto comentado ou realçado:</p>"
                  f"<div style='background:#F3F5F8;padding:8px;border-radius:6px'>{esc(r.anchor_text).replace(chr(10), '<br>')}</div>")
    thread = ""
    if r.kind in ("comentario", "resposta", "anotacao_pdf", "nota_celula"):
        items = ctx.engine.thread(r.segment_id)
        if len(items) > 1:
            lis = []
            for t in items:
                visible = t["visibility"] != "oculto" or show_hidden
                who = t["author_raw"] if visible else "(autor oculto)"
                pad = 18 * (t["depth"] if "depth" in t.keys() else 0)
                lis.append(f"<li style='margin-left:{pad}px'><b>{esc(who)}</b> <span style='color:{c['muted']}'>{esc(fmt_date(t['date']))}</span>: "
                           f"{esc(t['text']) if visible else '<i>conteúdo oculto</i>'}</li>")
            thread = f"<p style='font-weight:600;margin-top:12px'>Conversa do comentário</p><ul>{''.join(lis)}</ul>"
    if r.family == "email":
        msgs = ctx.engine.thread_messages(r.document_id)
        if len(msgs) > 1:
            lis = []
            for m in msgs:
                who = m["meta_author"] if (m["author_status"] == "autorizado" or show_hidden) else "remetente não autorizado"
                cur = " <b>(esta mensagem)</b>" if m["id"] == r.document_id else ""
                lis.append(f"<li>{esc(fmt_date(m['created_at']))} · {esc(who)} · {esc(m['title'])}{cur}</li>")
            thread += f"<p style='font-weight:600;margin-top:12px'>Mensagens da mesma conversa</p><ul>{''.join(lis)}</ul>"
    context = ""
    ctx_rows = ctx.engine.context(r.segment_id, 1)
    if ctx_rows and r.kind in ("corpo", "tabela", "diapositivo", "celula", "email_corpo", "pagina_ocr"):
        parts = []
        for t in ctx_rows:
            if t["visibility"] == "oculto" and not show_hidden and t["id"] != r.segment_id:
                continue
            style = "font-weight:600" if t["id"] == r.segment_id else f"color:{c['muted']}"
            parts.append(f"<p style='{style}'>{esc(t['text'][:600])}</p>")
        context = f"<p style='font-weight:600;margin-top:12px'>Contexto original</p>{''.join(parts)}"
    related = ""
    try:
        from ..services.relations import RelationFinder
        rels = RelationFinder(ctx.conn, {a["id"]: a for a in ctx.authors}).related(r.document_id, show_hidden, limit=8)
    except Exception:  # noqa: BLE001
        rels = []
    if rels:
        lis = "".join(f"<li><b>{esc(x.label)}</b>: {esc(x.filename)}" + (f" ({esc(x.title)})" if x.title else "")
                      + (f" · {esc(fmt_date(x.date)[:10])}" if x.date else "")
                      + f"<br><span style='color:{c['muted']}'>{esc(' '.join(x.reasons[:2]))}</span></li>" for x in rels)
        related = f"<p style='font-weight:600;margin-top:12px'>Documentos relacionados</p><ul>{lis}</ul>"
    just = "".join(f"<li>{esc(j)}</li>" for j in r.justification)
    border = c["inst"] if r.visibility == "institucional" else c["primary"]
    return f"""
        <div style='padding:4px 8px'>
        <p style='color:{border};font-weight:600;margin:0'>{esc(r.kind_label)}</p>
        <blockquote style='margin:8px 0;padding:10px 14px;border-left:4px solid {border};background:#F7F9FC;font-size:12pt'>
          {esc(r.quote).replace(chr(10), '<br>')}</blockquote>
        {anchor}
        <table style='margin-top:10px'>{''.join(rows)}</table>
        <p style='font-weight:600;margin-top:12px'>Justificação da correspondência</p><ul>{just}</ul>
        {thread}{context}{related}
        </div>"""


def citation_text(r: SearchResult) -> str:
    ref = [f"«{r.quote}»", f"Autor: {r.author_display} ({r.author_role_label})"]
    if r.comment_date:
        ref.append(f"Data: {fmt_date(r.comment_date)}")
    ref.append(f"Documento: {r.filename}")
    if r.location:
        ref.append(f"Localização: {r.location}")
    if r.paths:
        ref.append(f"Caminho: {r.paths[0]}")
    return "\n".join(ref)


def open_result(parent, r: SearchResult | None):
    if r and r.paths:
        try:
            open_path(r.attachment_of or r.paths[0])
        except (OSError, FileNotFoundError) as e:
            warn(parent, "Abrir documento", str(e))


def reveal_result(parent, r: SearchResult | None):
    if r and r.paths:
        try:
            reveal_in_folder(r.paths[0])
        except (OSError, FileNotFoundError) as e:
            warn(parent, "Abrir pasta", str(e))


def action_buttons(parent, getter) -> tuple[QHBoxLayout, list[QPushButton]]:
    lay = QHBoxLayout()
    b_open = QPushButton(icon("open", "white"), " Abrir documento")
    b_open.setObjectName("Primary")
    b_open.clicked.connect(lambda: open_result(parent, getter()))
    b_folder = QPushButton(icon("folder"), " Abrir pasta")
    b_folder.clicked.connect(lambda: reveal_result(parent, getter()))
    b_copy = QPushButton(icon("copy"), " Copiar citação e referência")
    b_copy.clicked.connect(lambda: getter() and QApplication.clipboard().setText(citation_text(getter())))
    for b in (b_open, b_folder, b_copy):
        lay.addWidget(b)
    lay.addStretch(1)
    return lay, [b_open, b_folder, b_copy]


class DetailDialog(QDialog):
    """Página de detalhe do contributo, numa janela própria."""

    def __init__(self, ctx: AppContext, r: SearchResult, show_hidden: bool = False, parent=None):
        super().__init__(parent)
        self.result = r
        self.setWindowTitle(f"Detalhe do contributo: {r.filename}")
        self.resize(900, 760)
        lay = QVBoxLayout(self)
        view = QTextBrowser()
        view.setOpenLinks(False)
        view.setHtml(detail_html(ctx, r, show_hidden))
        lay.addWidget(view, 1)
        buttons, _ = action_buttons(self, lambda: self.result)
        close = QPushButton("Fechar")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        lay.addLayout(buttons)
        self.view = view
