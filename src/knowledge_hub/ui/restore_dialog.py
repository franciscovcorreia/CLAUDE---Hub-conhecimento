"""Reposição guiada de uma cópia de segurança (base de dados e configurações)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox, QLabel, QListWidget,
                               QListWidgetItem, QVBoxLayout)

from ..services import backups
from .common import ask, info, warn


class RestoreDialog(QDialog):
    """1. escolher uma cópia verificada; 2. confirmar; 3. guardar o estado atual e repor; 4. reabrir."""

    def __init__(self, config, close_connection, parent=None, reason: str = "", quit_after: bool = True):
        super().__init__(parent)
        self.quit_after = quit_after
        self.config = config
        self.close_connection = close_connection
        self.restored = None
        self.setWindowTitle("Repor cópia de segurança")
        self.resize(760, 460)
        lay = QVBoxLayout(self)
        intro = QLabel(
            (f"<p><b>{reason}</b></p>" if reason else "") +
            "<p>Escolha a cópia a repor. Cada cópia foi verificada (integridade da base de dados e do índice de "
            "texto). Antes da reposição, o estado atual é guardado como cópia «antes da reposição», que pode "
            "ser reposta depois se necessário. Os documentos originais nunca são alterados.</p>" +
            ("<p>No fim, a aplicação fecha para que a cópia reposta seja aberta de novo.</p>" if quit_after else
             "<p>No fim, a aplicação abre a cópia reposta.</p>"))
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        self.with_config = QCheckBox("Repor também as configurações (autores, padrões, taxonomia e definições)")
        self.with_config.setChecked(True)
        lay.addWidget(self.with_config)
        bb = QDialogButtonBox()
        self.b_ok = bb.addButton("Repor a cópia escolhida", QDialogButtonBox.AcceptRole)
        bb.addButton("Cancelar", QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.do_restore)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.items = backups.list_backups(config)
        for b in self.items:
            it = QListWidgetItem(f"{b.path.name}\n{backups.describe(b)}")
            it.setData(Qt.UserRole, b)
            if not b.ok:
                it.setFlags(it.flags() & ~Qt.ItemIsEnabled)
            self.list.addItem(it)
        first_ok = next((i for i, b in enumerate(self.items) if b.ok), None)
        if first_ok is not None:
            self.list.setCurrentRow(first_ok)
        else:
            self.list.addItem("Não existem cópias de segurança válidas.")
            self.b_ok.setEnabled(False)

    def selected(self):
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it is not None else None

    def do_restore(self, confirm: bool = True):
        b = self.selected()
        if b is None or not b.ok:
            warn(self, "Repor cópia", "Escolha uma cópia válida.")
            return
        if confirm and not ask(self, "Confirmar reposição",
                               f"Repor a cópia de {b.created.replace('T', ' ')} ({b.documents} documento(s))?\n\n"
                               "O estado atual será guardado antes como cópia «antes da reposição»."):
            return
        try:
            self.restored = backups.restore(self.config, b.path, self.with_config.isChecked(), self.close_connection)
        except (OSError, ValueError) as e:
            warn(self, "Repor cópia", f"Não foi possível repor a cópia:\n{e}")
            return
        msg = f"Cópia reposta: {self.restored.restored.name}."
        if self.restored.safety_copy:
            msg += f"\nEstado anterior guardado em:\n{self.restored.safety_copy}"
        if confirm:
            info(self, "Reposição concluída", msg + ("\n\nA aplicação vai fechar. Abra-a novamente."
                                                     if self.quit_after else ""))
        self.accept()
        app = QApplication.instance()
        if confirm and self.quit_after and app is not None:
            app.quit()
