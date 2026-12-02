"""Página inicial: pesquisa central, indicadores e acessos rápidos."""
from __future__ import annotations

import json

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QVBoxLayout, QWidget)

from ..core.classify import DOC_KIND_LABELS
from .common import AppContext, Card, Page, fmt_date
from .icons import icon


class FlowRow(QWidget):
    """Linha de botões-etiqueta que passa para a linha seguinte quando necessário."""

    def __init__(self):
        super().__init__()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(8)
        self.grid.setVerticalSpacing(8)

    def set_buttons(self, buttons: list[QPushButton], per_row: int = 6):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        for i, b in enumerate(buttons):
            self.grid.addWidget(b, i // per_row, i % per_row)


class HomePage(Page):
    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Knowledge Hub",
                         "Inteligência documental e recuperação de conhecimento institucional. "
                         "Todo o processamento é feito neste computador, sem ligação à Internet.")
        row = QHBoxLayout()
        self.box = QLineEdit()
        self.box.setObjectName("SearchBox")
        self.box.setPlaceholderText("O que procura? Ex.: cabos submarinos, sandboxes de IA, faixa dos 26 GHz")
        self.box.returnPressed.connect(self.search)
        go = QPushButton(icon("search", "white"), "  Pesquisar")
        go.setObjectName("Primary")
        go.clicked.connect(self.search)
        row.addWidget(self.box, 1)
        row.addWidget(go)
        self.root.addLayout(row)

        cards = QHBoxLayout()
        self.c_docs = Card("0", "Documentos indexados")
        self.c_auth = Card("0", "Contributos de autores autorizados",
                           "Comentários, alterações, anotações e textos com autor da lista de autores autorizados.")
        self.c_inst = Card("0", "Documentos institucionais GIM / GIN / CIG")
        self.c_err = Card("0", "Ficheiros com erro de leitura")
        self.c_last = Card("—", "Última atualização")
        for cd in (self.c_docs, self.c_auth, self.c_inst, self.c_err, self.c_last):
            cards.addWidget(cd, 1)
        self.root.addLayout(cards)

        t = QLabel("Temas com contributos")
        t.setObjectName("SectionTitle")
        self.root.addWidget(t)
        self.chips = FlowRow()
        self.root.addWidget(self.chips)

        cols = QHBoxLayout()
        left = QVBoxLayout()
        t2 = QLabel("Contributos institucionais identificados")
        t2.setObjectName("SectionTitle")
        left.addWidget(t2)
        self.inst_list = QListWidget()
        self.inst_list.itemDoubleClicked.connect(self._open_inst)
        left.addWidget(self.inst_list, 1)
        cols.addLayout(left, 3)
        right = QVBoxLayout()
        t3 = QLabel("Ações rápidas")
        t3.setObjectName("SectionTitle")
        right.addWidget(t3)
        b1 = QPushButton(icon("plus"), "  Adicionar pasta")
        b1.clicked.connect(lambda: ctx.navigate.emit("biblioteca:add"))
        b2 = QPushButton(icon("refresh"), "  Atualizar toda a biblioteca")
        b2.clicked.connect(lambda: ctx.navigate.emit("biblioteca:update"))
        b3 = QPushButton(icon("alert"), "  Ver estado e erros de processamento")
        b3.clicked.connect(lambda: ctx.navigate.emit("processamento"))
        b4 = QPushButton(icon("file"), "  Criar biblioteca de demonstração (dados fictícios)")
        b4.clicked.connect(lambda: ctx.navigate.emit("biblioteca:demo"))
        for b in (b1, b2, b3, b4):
            b.setStyleSheet("text-align:left; padding:10px 14px;")
            right.addWidget(b)
        right.addStretch(1)
        self.empty_hint = QLabel("A biblioteca está vazia. Comece por adicionar uma ou mais pastas.")
        self.empty_hint.setWordWrap(True)
        self.empty_hint.setObjectName("Muted")
        right.addWidget(self.empty_hint)
        cols.addLayout(right, 2)
        self.root.addLayout(cols, 1)

    def search(self):
        self.ctx.search_requested.emit({"text": self.box.text()})

    def _open_inst(self, item: QListWidgetItem):
        self.ctx.navigate.emit("institucionais")

    def refresh(self):
        c = self.ctx.conn
        docs = c.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        auth = c.execute("SELECT COUNT(*) FROM segments WHERE visibility='autorizado' AND kind NOT IN "
                         "('corpo','titulo','tabela','cabecalho','celula','diapositivo')").fetchone()[0]
        inst = c.execute("SELECT COUNT(*) FROM documents WHERE is_institutional=1").fetchone()[0]
        errs = c.execute("SELECT COUNT(*) FROM files WHERE status='erro'").fetchone()[0]
        last = c.execute("SELECT finished_at FROM runs WHERE finished_at IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()
        self.c_docs.value.setText(f"{docs:,}".replace(",", " "))
        self.c_auth.value.setText(f"{auth:,}".replace(",", " "))
        self.c_inst.value.setText(str(inst))
        self.c_err.value.setText(str(errs))
        self.c_last.value.setText(fmt_date(last[0])[:16] if last else "—")
        self.c_last.value.setStyleSheet("font-size: 13pt;")
        counts = dict(c.execute(
            "SELECT theme_id, COUNT(*) FROM segment_themes st JOIN segments s ON s.id=st.segment_id "
            "WHERE s.visibility!='oculto' GROUP BY theme_id").fetchall())
        buttons = []
        for th in sorted(self.ctx.taxonomy.themes, key=lambda t: -counts.get(t["id"], 0)):
            n = counts.get(th["id"], 0)
            if not n:
                continue
            b = QPushButton(f"{th['label']}  {n}")
            b.setObjectName("Chip")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, tid=th["id"]: self.ctx.search_requested.emit({"text": "", "theme": tid}))
            buttons.append(b)
        self.chips.set_buttons(buttons[:18])
        self.inst_list.clear()
        for r in c.execute("SELECT d.id, d.title, d.labels, d.doc_kind, d.class_confidence, "
                           "(SELECT name FROM files f WHERE f.document_id=d.id LIMIT 1) AS name "
                           "FROM documents d WHERE d.is_institutional=1 ORDER BY d.modified_at DESC LIMIT 50"):
            labels = "/".join(json.loads(r["labels"] or "[]"))
            kind = DOC_KIND_LABELS.get(r["doc_kind"] or "", "")
            it = QListWidgetItem(f"{labels or 'Contributo'} · {r['title'] or r['name']}" +
                                 (f"  ·  {kind}" if kind else "") + f"  (confiança {r['class_confidence']})")
            it.setData(Qt.UserRole, r["title"])
            self.inst_list.addItem(it)
        self.empty_hint.setVisible(not self.ctx.library.folders())
