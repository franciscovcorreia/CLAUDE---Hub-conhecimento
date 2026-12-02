"""Janela principal: navegação lateral simples e páginas."""
from __future__ import annotations

import tempfile

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from .. import __version__
from ..config import APP_NAME
from .common import AppContext, ask, info
from .icons import nav_icon
from .page_admin import AuthorsPage, DocumentsPage, InstitutionalPage, ProcessingPage, SettingsPage, ThemesPage
from .page_analysis import AnalysisPage
from .page_home import HomePage
from .page_library import LibraryPage
from .page_search import SearchPage
from .page_sheets import SheetsPage

NAV = [
    ("inicio", "Painel", "home"),
    ("pesquisa", "Pesquisa", "search"),
    ("biblioteca", "Biblioteca", "folder"),
    ("institucionais", "Contributos GIM/GIN/CIG", "star"),
    ("analise", "Analisar documento novo", "open"),
    ("fichas", "Fichas temáticas", "tag"),
    ("documentos", "Documentos", "file"),
    ("processamento", "Processamento e erros", "alert"),
    ("temas", "Gestão temática", "tag"),
    ("autores", "Autores autorizados", "users"),
    ("definicoes", "Definições", "settings"),
]


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext):
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(f"{APP_NAME}: inteligência documental")
        self.resize(1360, 860)
        central = QWidget()
        lay = QHBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        side = QWidget()
        side.setObjectName("Sidebar")
        side.setFixedWidth(280)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 18, 14, 14)
        sl.setSpacing(4)
        title = QLabel(APP_NAME)
        title.setObjectName("AppTitle")
        sub = QLabel("Recuperação de conhecimento\ninstitucional")
        sub.setObjectName("AppSubtitle")
        sl.addWidget(title)
        sl.addWidget(sub)
        sl.addSpacing(16)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, label, ic in NAV:
            b = QPushButton(nav_icon(ic), "  " + label)
            b.setObjectName("NavButton")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            self.group.addButton(b)
            self.buttons[key] = b
            sl.addWidget(b)
        sl.addStretch(1)
        local = QLabel("● Funcionamento local\nSem ligação a serviços externos")
        local.setObjectName("AppSubtitle")
        local.setStyleSheet("color:#2E6B30;")
        sl.addWidget(local)
        ver = QLabel(f"Versão {__version__}")
        ver.setObjectName("AppSubtitle")
        sl.addWidget(ver)
        lay.addWidget(side)

        self.stack = QStackedWidget()
        self.pages = {
            "inicio": HomePage(ctx), "pesquisa": SearchPage(ctx), "biblioteca": LibraryPage(ctx),
            "documentos": DocumentsPage(ctx), "institucionais": InstitutionalPage(ctx), "analise": AnalysisPage(ctx), "fichas": SheetsPage(ctx),
            "processamento": ProcessingPage(ctx), "temas": ThemesPage(ctx), "autores": AuthorsPage(ctx),
            "definicoes": SettingsPage(ctx),
        }
        for p in self.pages.values():
            self.stack.addWidget(p)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage(f"Dados locais em {ctx.config.home}")

        ctx.navigate.connect(self.on_navigate)
        ctx.search_requested.connect(self.on_search_request)
        ctx.data_changed.connect(self.on_data_changed)
        self.go("inicio")

    def go(self, key: str):
        page = self.pages[key]
        self.buttons[key].setChecked(True)
        page.refresh()
        self.stack.setCurrentWidget(page)

    def on_navigate(self, target: str):
        key, _, action = target.partition(":")
        self.go(key)
        lib: LibraryPage = self.pages["biblioteca"]
        if action == "add":
            lib.add_folder()
        elif action == "update":
            lib.start()
        elif action == "resume":
            lib.start(resume=True)
        elif action == "demo":
            self.create_demo()

    def on_search_request(self, req: dict):
        self.go("pesquisa")
        self.pages["pesquisa"].apply_request(req)

    def on_data_changed(self):
        self.ctx.reload()
        for p in self.pages.values():
            if p is self.stack.currentWidget():
                p.refresh()
        self.pages["pesquisa"].load_facets()

    def create_demo(self):
        from ..demo.generate import generate

        base = QFileDialog.getExistingDirectory(self, "Pasta onde criar a biblioteca de demonstração",
                                                tempfile.gettempdir())
        if not base:
            return
        if not ask(self, "Demonstração", "Será criada a pasta EXEMPLO_Biblioteca com ficheiros fictícios e "
                                         "acrescentada à biblioteca. Continuar?"):
            return
        root = generate(base)
        lib: LibraryPage = self.pages["biblioteca"]
        for sub in ("Pasta_A_Inovacao", "Pasta_B_Contributos", "Pasta_C_Consultas_Publicas"):
            try:
                self.ctx.library.add_folder(str(root / sub))
            except ValueError:
                pass
        info(self, "Demonstração", f"Biblioteca de demonstração criada em:\n{root}\n\nA indexação vai começar.")
        lib.refresh()
        lib.start()

    def closeEvent(self, event):
        lib: LibraryPage = self.pages["biblioteca"]
        if lib.is_busy():
            if not ask(self, "Indexação em curso", "Existe uma indexação em curso. Pretende interrompê-la e sair? "
                                                   "Pode retomá-la mais tarde."):
                event.ignore()
                return
            lib.worker.cancel()
            lib.worker.wait(30000)
        event.accept()
