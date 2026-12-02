"""Gráficos de barras simples e legíveis (desenhados com QPainter, sem dependências externas)."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from .theme import COLORS


class BarChart(QWidget):
    """Barras horizontais (categorias longas) ou verticais (séries temporais), com valores escritos."""

    clicked = Signal(object)

    def __init__(self, horizontal: bool = True, empty_text: str = "Sem dados"):
        super().__init__()
        self.horizontal = horizontal
        self.empty_text = empty_text
        self.items: list[tuple[str, int, object]] = []
        self._rects: list[tuple[QRectF, int]] = []
        self.setMinimumHeight(180)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)

    def set_data(self, items: list[tuple[str, int, object]]):
        self.items = items
        self.setCursor(Qt.PointingHandCursor if items else Qt.ArrowCursor)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        p.setPen(QColor(COLORS["muted"]))
        self._rects = []
        if not self.items:
            p.drawText(rect, Qt.AlignCenter, self.empty_text)
            return
        maxv = max(v for _, v, _ in self.items) or 1
        fm = p.fontMetrics()
        bar = QColor(COLORS["primary"])
        if self.horizontal:
            label_w = min(rect.width() * 0.45, max(fm.horizontalAdvance(l) for l, _, _ in self.items) + 12)
            row_h = min(30.0, rect.height() / len(self.items))
            for i, (label, v, _) in enumerate(self.items):
                y = rect.top() + i * row_h
                p.setPen(QColor(COLORS["text"]))
                p.drawText(QRectF(rect.left(), y, label_w - 8, row_h), Qt.AlignRight | Qt.AlignVCenter,
                           fm.elidedText(label, Qt.ElideRight, int(label_w - 8)))
                avail = rect.width() - label_w - 44
                w = max(2.0, avail * v / maxv)
                r = QRectF(rect.left() + label_w, y + row_h * 0.2, w, row_h * 0.6)
                p.setPen(Qt.NoPen)
                p.setBrush(bar)
                p.drawRoundedRect(r, 3, 3)
                p.setPen(QColor(COLORS["text"]))
                p.drawText(QRectF(r.right() + 6, y, 40, row_h), Qt.AlignLeft | Qt.AlignVCenter, str(v))
                self._rects.append((QRectF(rect.left(), y, rect.width(), row_h), i))
        else:
            n = len(self.items)
            bottom = rect.bottom() - fm.height() - 6
            top = rect.top() + fm.height() + 4
            slot = rect.width() / n
            bw = min(48.0, slot * 0.6)
            for i, (label, v, _) in enumerate(self.items):
                x = rect.left() + i * slot + (slot - bw) / 2
                h = max(2.0, (bottom - top) * v / maxv)
                r = QRectF(x, bottom - h, bw, h)
                p.setPen(Qt.NoPen)
                p.setBrush(bar)
                p.drawRoundedRect(r, 3, 3)
                p.setPen(QColor(COLORS["text"]))
                p.drawText(QRectF(x - 20, r.top() - fm.height() - 2, bw + 40, fm.height()), Qt.AlignCenter, str(v))
                p.setPen(QColor(COLORS["muted"]))
                p.drawText(QRectF(rect.left() + i * slot, bottom + 4, slot, fm.height()), Qt.AlignCenter, label)
                self._rects.append((QRectF(rect.left() + i * slot, rect.top(), slot, rect.height()), i))
            p.setPen(QColor(COLORS["border"]))
            p.drawLine(int(rect.left()), int(bottom), int(rect.right()), int(bottom))

    def _hit(self, pos):
        for r, i in self._rects:
            if r.contains(pos):
                return i
        return None

    def mouseMoveEvent(self, e):
        i = self._hit(e.position())
        if i is not None:
            label, v, _ = self.items[i]
            QToolTip.showText(e.globalPosition().toPoint(), f"{label}: {v}", self)

    def mousePressEvent(self, e):
        i = self._hit(e.position())
        if i is not None:
            self.clicked.emit(self.items[i][2])


