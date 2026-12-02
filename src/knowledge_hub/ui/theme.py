"""Tema visual: cores discretas, contraste adequado (WCAG AA) e tipografia legível."""
from __future__ import annotations

COLORS = {
    "bg": "#F4F6F9",
    "surface": "#FFFFFF",
    "sidebar": "#EAEFF5",
    "primary": "#1F4E79",
    "primary_hover": "#2A6196",
    "primary_soft": "#DCE8F4",
    "text": "#1F2933",
    "muted": "#56616F",
    "border": "#D5DCE4",
    "success": "#2E6B30",
    "success_soft": "#E3F1E3",
    "warning": "#8A4B00",
    "warning_soft": "#FCEFD9",
    "danger": "#A3231B",
    "danger_soft": "#F9E1DF",
    "inst": "#5B3E8C",
    "inst_soft": "#ECE5F6",
    "highlight": "#FFF1B8",
}


def stylesheet(font_pt: int = 11) -> str:
    c = COLORS
    return f"""
    QWidget {{ color: {c['text']}; font-size: {font_pt}pt; }}
    QMainWindow, QWidget#Page {{ background: {c['bg']}; }}
    QWidget#Sidebar {{ background: {c['sidebar']}; border-right: 1px solid {c['border']}; }}
    QLabel#AppTitle {{ font-size: {font_pt + 5}pt; font-weight: 600; color: {c['primary']}; }}
    QLabel#AppSubtitle {{ color: {c['muted']}; font-size: {font_pt - 1}pt; }}
    QLabel#PageTitle {{ font-size: {font_pt + 7}pt; font-weight: 600; }}
    QLabel#PageHint {{ color: {c['muted']}; }}
    QLabel#Muted {{ color: {c['muted']}; }}
    QLabel#SectionTitle {{ font-size: {font_pt + 2}pt; font-weight: 600; margin-top: 8px; }}
    QPushButton#NavButton {{
        text-align: left; padding: 10px 14px; border: none; border-radius: 8px;
        background: transparent; color: {c['text']}; font-size: {font_pt}pt;
    }}
    QPushButton#NavButton:hover {{ background: {c['primary_soft']}; }}
    QPushButton#NavButton:checked {{ background: {c['primary']}; color: white; font-weight: 600; }}
    QPushButton {{
        background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 6px;
        padding: 7px 14px;
    }}
    QPushButton:hover {{ border-color: {c['primary']}; }}
    QPushButton:disabled {{ color: #9AA3AE; background: #F0F2F5; }}
    QPushButton#Primary {{ background: {c['primary']}; color: white; border: 1px solid {c['primary']}; font-weight: 600; }}
    QPushButton#Primary:hover {{ background: {c['primary_hover']}; }}
    QPushButton#Danger {{ color: {c['danger']}; }}
    QPushButton#Chip {{ border-radius: 14px; padding: 5px 12px; background: {c['primary_soft']}; border: none; }}
    QPushButton#Chip:hover {{ background: #C9DBEE; }}
    QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{
        background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 6px; padding: 6px 8px;
    }}
    QLineEdit:focus, QComboBox:focus {{ border: 2px solid {c['primary']}; }}
    QLineEdit#SearchBox {{ font-size: {font_pt + 3}pt; padding: 10px 14px; border-radius: 10px; }}
    QFrame#Card {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px; }}
    QLabel#CardValue {{ font-size: {font_pt + 10}pt; font-weight: 600; color: {c['primary']}; }}
    QLabel#CardLabel {{ color: {c['muted']}; }}
    QTableWidget, QTableView, QListWidget, QTreeWidget, QTextBrowser {{
        background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px;
        gridline-color: #EEF1F4; selection-background-color: {c['primary_soft']}; selection-color: {c['text']};
    }}
    QHeaderView::section {{ background: #F0F3F7; border: none; border-bottom: 1px solid {c['border']}; padding: 6px; font-weight: 600; }}
    QProgressBar {{ border: 1px solid {c['border']}; border-radius: 6px; text-align: center; background: {c['surface']}; height: 18px; }}
    QProgressBar::chunk {{ background: {c['primary']}; border-radius: 5px; }}
    QCheckBox {{ spacing: 8px; }}
    QSplitter::handle {{ background: {c['bg']}; }}
    QToolTip {{ background: {c['text']}; color: white; border: none; padding: 6px; }}
    QStatusBar {{ background: {c['surface']}; border-top: 1px solid {c['border']}; color: {c['muted']}; }}
    """
