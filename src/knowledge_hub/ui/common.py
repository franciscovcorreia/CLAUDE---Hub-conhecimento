"""Contexto partilhado pelas páginas e componentes reutilizáveis."""
from __future__ import annotations

import html
import sqlite3

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..config import Config
from ..core.taxonomy import Taxonomy
from ..indexing.library import Library
from ..indexing.service import IndexService
from ..search.engine import SearchEngine
from ..storage import db


class AppContext(QObject):
    """Estado partilhado: configuração, base de dados e serviços."""

    data_changed = Signal()          # índice alterado (após indexação, edição de autores, etc.)
    navigate = Signal(str)           # pedido de mudança de página
    search_requested = Signal(dict)  # pesquisa a partir de outra página

    def __init__(self, config: Config):
        super().__init__()
        self.config = config
        self.conn: sqlite3.Connection = db.connect(config.db_path)
        self.library = Library(self.conn)
        self.service = IndexService(config)
        # aplica as regras de visibilidade em vigor a índices criados por versões anteriores (sem reler ficheiros)
        from ..indexing.service import recompute_visibility
        from ..storage.db import transaction
        with transaction(self.conn):
            recompute_visibility(self.conn)
        self.reload()

    def reload(self):
        self.authors = self.config.load_authors()
        self.taxonomy = Taxonomy(self.config.load_taxonomy())
        self.engine = SearchEngine(self.conn, self.taxonomy, {a["id"]: a for a in self.authors},
                                   record_history=self.config.settings.record_search_history)


def page_header(title: str, hint: str = "") -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 8)
    lay.setSpacing(2)
    t = QLabel(title)
    t.setObjectName("PageTitle")
    lay.addWidget(t)
    if hint:
        h = QLabel(hint)
        h.setObjectName("PageHint")
        h.setWordWrap(True)
        lay.addWidget(h)
    return w


class Page(QWidget):
    def __init__(self, ctx: AppContext, title: str, hint: str = ""):
        super().__init__()
        self.ctx = ctx
        self.setObjectName("Page")
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(28, 22, 28, 18)
        self.root.setSpacing(10)
        self.root.addWidget(page_header(title, hint))

    def refresh(self):
        """Atualiza a página quando fica visível ou os dados mudam."""


class Card(QFrame):
    def __init__(self, value: str, label: str, tooltip: str = ""):
        super().__init__()
        self.setObjectName("Card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        self.value = QLabel(value)
        self.value.setObjectName("CardValue")
        self.label = QLabel(label)
        self.label.setObjectName("CardLabel")
        self.label.setWordWrap(True)
        lay.addWidget(self.value)
        lay.addWidget(self.label)
        if tooltip:
            self.setToolTip(tooltip)


def make_table(headers: list[str], stretch: int | None = None) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    t.setAlternatingRowColors(False)
    t.setWordWrap(False)
    hh = t.horizontalHeader()
    hh.setSectionResizeMode(QHeaderView.Interactive)
    hh.setStretchLastSection(stretch is None)
    if stretch is not None:
        hh.setSectionResizeMode(stretch, QHeaderView.Stretch)
    return t


def fill_table(table: QTableWidget, rows: list[list], data: list | None = None) -> None:
    table.setSortingEnabled(False)
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            item = QTableWidgetItem("" if val is None else str(val))
            item.setToolTip("" if val is None else str(val))
            if c == 0 and data is not None:
                item.setData(Qt.UserRole, data[r])
            table.setItem(r, c, item)
    table.resizeColumnsToContents()
    for c in range(table.columnCount()):
        if table.columnWidth(c) > 420:
            table.setColumnWidth(c, 420)
    table.setSortingEnabled(True)


def selected_data(table: QTableWidget):
    rows = table.selectionModel().selectedRows() if table.selectionModel() else []
    if not rows:
        return None
    item = table.item(rows[0].row(), 0)
    return item.data(Qt.UserRole) if item else None


def row_layout(*widgets, stretch_end: bool = True) -> QHBoxLayout:
    lay = QHBoxLayout()
    lay.setSpacing(8)
    for w in widgets:
        lay.addWidget(w)
    if stretch_end:
        lay.addStretch(1)
    return lay


def info(parent, title: str, text: str):
    QMessageBox.information(parent, title, text)


def warn(parent, title: str, text: str):
    QMessageBox.warning(parent, title, text)


def ask(parent, title: str, text: str) -> bool:
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes


def esc(s) -> str:
    return html.escape("" if s is None else str(s))


def fmt_date(s: str | None) -> str:
    if not s:
        return ""
    s = s.replace("T", " ")
    if s.endswith("Z"):
        s = s[:-1] + " UTC"
    return s[:20] if not s.endswith("UTC") else s
