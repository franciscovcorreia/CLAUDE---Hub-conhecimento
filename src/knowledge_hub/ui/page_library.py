"""Biblioteca: várias pastas, exclusões, atualização, retoma e documentos encontrados."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QListWidget, QProgressBar, QPushButton,
                               QSplitter, QVBoxLayout, QWidget)

from ..services.sync_folders import warning_for_library
from .common import AppContext, Page, ask, fill_table, info, make_table, selected_data, warn
from .icons import icon
from .workers import IndexWorker

STATUS_PT = {"pendente": "Pendente", "indexado": "Indexado", "erro": "Erro", "ignorado": "Ignorado",
             "em_falta": "Em falta"}


class LibraryPage(Page):
    def __init__(self, ctx: AppContext):
        super().__init__(ctx, "Biblioteca",
                         "Pastas incluídas na pesquisa. Cada pasta é percorrida com todas as subpastas, sem limite "
                         "de profundidade. Ficheiros comuns a pastas sobrepostas são processados uma única vez.")
        self.worker: IndexWorker | None = None
        bar = QHBoxLayout()
        self.b_add = QPushButton(icon("plus", "white"), "  Adicionar pasta")
        self.b_add.setObjectName("Primary")
        self.b_add.clicked.connect(self.add_folder)
        self.b_remove = QPushButton(icon("x"), "  Remover pasta")
        self.b_remove.setObjectName("Danger")
        self.b_remove.clicked.connect(self.remove_folder)
        self.b_excl = QPushButton("Excluir subpasta…")
        self.b_excl.clicked.connect(self.add_exclusion)
        self.b_upd_one = QPushButton(icon("refresh"), "  Atualizar pasta")
        self.b_upd_one.clicked.connect(lambda: self.start(selected_only=True))
        self.b_upd_all = QPushButton(icon("refresh"), "  Atualizar toda a biblioteca")
        self.b_upd_all.clicked.connect(lambda: self.start())
        self.b_resume = QPushButton("Retomar indexação")
        self.b_resume.setToolTip("Processa os ficheiros que ficaram pendentes numa indexação interrompida.")
        self.b_resume.clicked.connect(lambda: self.start(resume=True))
        self.b_cancel = QPushButton(icon("stop"), "  Cancelar")
        self.b_cancel.clicked.connect(self.cancel)
        self.b_cancel.setEnabled(False)
        for b in (self.b_add, self.b_remove, self.b_excl, self.b_upd_one, self.b_upd_all, self.b_resume, self.b_cancel):
            bar.addWidget(b)
        bar.addStretch(1)
        self.b_demo = QPushButton(icon("file"), "  Biblioteca de demonstração…")
        self.b_demo.setToolTip("Cria uma pasta com documentos fictícios (prefixo EXEMPLO_) e indexa-a. "
                               "Recomendado para os primeiros testes.")
        self.b_demo.clicked.connect(lambda: self.ctx.navigate.emit("biblioteca:demo"))
        bar.addWidget(self.b_demo)
        self.root.addLayout(bar)

        prog = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.status = QLabel("")
        self.status.setObjectName("Muted")
        prog.addWidget(self.progress, 2)
        prog.addWidget(self.status, 3)
        self.root.addLayout(prog)

        split = QSplitter(Qt.Vertical)
        top = QWidget()
        tl = QHBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        self.folders = make_table(["Pasta (caminho completo)", "Estado", "Subpastas", "Documentos", "Processados",
                                   "Pendentes", "Erros", "Contributos GIN", "Formatos encontrados",
                                   "Última atualização"], stretch=0)
        self.folders.itemSelectionChanged.connect(self.on_folder)
        tl.addWidget(self.folders, 3)
        ex = QVBoxLayout()
        lab = QLabel("Subpastas excluídas")
        lab.setObjectName("SectionTitle")
        ex.addWidget(lab)
        self.excl = QListWidget()
        ex.addWidget(self.excl, 1)
        rm = QPushButton("Voltar a incluir")
        rm.clicked.connect(self.remove_exclusion)
        ex.addWidget(rm)
        tl.addLayout(ex, 1)
        split.addWidget(top)
        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        lab2 = QLabel("Documentos encontrados na pasta selecionada")
        lab2.setObjectName("SectionTitle")
        bl.addWidget(lab2)
        self.files = make_table(["Nome", "Estado", "Mensagem", "Caminho completo"])
        bl.addWidget(self.files)
        split.addWidget(bottom)
        split.setSizes([260, 320])
        self.root.addWidget(split, 1)

    # ------------------------------------------------------------------
    def refresh(self):
        folders = self.ctx.library.folders()
        cur = selected_data(self.folders)
        fill_table(self.folders, [[f.path, f.last_status or "", f.subfolders, f.file_count, f.indexed_count,
                                   f.pending_count, f.error_count, f.priority_count, f.formats_text,
                                   (f.last_scan_at or "").replace("T", " ")] for f in folders],
                   [f.id for f in folders])
        target = 0 if self.folders.rowCount() else None
        for r in range(self.folders.rowCount()):
            if self.folders.item(r, 0).data(Qt.UserRole) == cur:
                target = r
        if target is not None:
            self.folders.selectRow(target)
        pend = self.ctx.conn.execute("SELECT COUNT(*) FROM files WHERE status='pendente'").fetchone()[0]
        self.b_resume.setText(f"Retomar indexação ({pend})" if pend else "Retomar indexação")
        self.on_folder()

    def on_folder(self):
        fid = selected_data(self.folders)
        self.excl.clear()
        if fid is None:
            fill_table(self.files, [])
            return
        for p in self.ctx.library.exclusions(fid):
            self.excl.addItem(p)
        rows = self.ctx.library.folder_files(fid)
        fill_table(self.files, [[r["name"], STATUS_PT.get(r["status"], r["status"]), r["error"] or "", r["path"]]
                                for r in rows], [r["path"] for r in rows])

    def add_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Selecionar pasta a incluir")
        if not path:
            return
        self.add_path(path)

    def add_path(self, path: str, ask_index: bool = True):
        try:
            fid, warnings = self.ctx.library.add_folder(path)
        except ValueError as e:
            warn(self, "Adicionar pasta", str(e))
            return
        if warnings:
            info(self, "Pastas sobrepostas", "\n".join(warnings))
        sync = warning_for_library(path)
        if sync:
            warn(self, "Pasta sincronizada", sync)
        self.refresh()
        self.ctx.data_changed.emit()
        if ask_index and ask(self, "Indexar", f"Pasta adicionada:\n{path}\n\nPretende indexá-la agora?"):
            self.start(folder_ids=[fid])

    def remove_folder(self):
        fid = selected_data(self.folders)
        if fid is None:
            return
        path = self.folders.item(self.folders.currentRow(), 0).text()
        if ask(self, "Remover pasta", f"Remover a pasta da biblioteca?\n{path}\n\nOs ficheiros no disco não são "
                                      "alterados; apenas deixam de constar do índice (salvo se pertencerem a outra pasta)."):
            self.ctx.library.remove_folder(fid)
            self.refresh()
            self.ctx.data_changed.emit()

    def add_exclusion(self):
        fid = selected_data(self.folders)
        if fid is None:
            warn(self, "Excluir subpasta", "Selecione primeiro a pasta na tabela.")
            return
        base = self.folders.item(self.folders.currentRow(), 0).text()
        path = QFileDialog.getExistingDirectory(self, "Subpasta a excluir", base)
        if not path:
            return
        try:
            self.ctx.library.add_exclusion(fid, path)
        except ValueError as e:
            warn(self, "Excluir subpasta", str(e))
            return
        self.refresh()
        self.ctx.data_changed.emit()

    def remove_exclusion(self):
        fid = selected_data(self.folders)
        it = self.excl.currentItem()
        if fid is None or it is None:
            return
        self.ctx.library.remove_exclusion(fid, it.text())
        self.refresh()
        info(self, "Subpasta incluída", "A subpasta volta a ser incluída na próxima atualização da pasta.")

    # indexação -----------------------------------------------------------
    def start(self, selected_only: bool = False, resume: bool = False, folder_ids=None):
        if self.worker is not None:
            return
        if selected_only:
            fid = selected_data(self.folders)
            if fid is None:
                warn(self, "Atualizar pasta", "Selecione a pasta a atualizar.")
                return
            folder_ids = [fid]
        if not resume and not self.ctx.library.folders():
            warn(self, "Atualizar", "Adicione primeiro uma pasta à biblioteca.")
            return
        self.worker = IndexWorker(self.ctx.service, folder_ids=folder_ids, scan=not resume, parent=self)
        self.worker.progress.connect(self.on_progress)
        self.worker.done.connect(self.on_done)
        self.worker.failed.connect(self.on_failed)
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)
        self.status.setText("A iniciar…")
        self._busy(True)
        self.worker.start()

    def _busy(self, busy: bool):
        for b in (self.b_add, self.b_remove, self.b_excl, self.b_upd_one, self.b_upd_all, self.b_resume):
            b.setEnabled(not busy)
        self.b_cancel.setEnabled(busy)

    def cancel(self):
        if self.worker:
            self.worker.cancel()
            self.status.setText("A cancelar após o ficheiro em curso…")

    def on_progress(self, phase: str, done: int, total: int, msg: str):
        if total:
            self.progress.setRange(0, total)
            self.progress.setValue(done)
            self.status.setText(f"{phase.capitalize()}: {done} de {total}: {os.path.basename(msg)}")
        else:
            self.progress.setRange(0, 0)
            self.status.setText(f"{phase.capitalize()}… {os.path.basename(msg) if msg else ''}")

    def on_done(self, report):
        self.worker = None
        self._busy(False)
        self.progress.setVisible(False)
        sc = report.scan or {}
        msg = (f"Indexação {report.status} em {report.seconds:.0f} s. "
               f"Novos: {sc.get('new', 0)}, alterados: {sc.get('changed', 0)}, removidos: {sc.get('removed', 0)}; "
               f"indexados: {report.indexed}, duplicados reaproveitados: {report.reused}, anexos: {report.attachments}, "
               f"parciais: {report.partial}, erros: {report.errors}.")
        if sc.get("unavailable"):
            msg += f" Pastas indisponíveis: {len(sc['unavailable'])}."
        self.status.setText(msg)
        self.refresh()
        self.ctx.data_changed.emit()

    def on_failed(self, err: str):
        self.worker = None
        self._busy(False)
        self.progress.setVisible(False)
        self.status.setText("A indexação falhou. Consulte Processamento e erros.")
        warn(self, "Indexação", err)
        self.refresh()

    def is_busy(self) -> bool:
        return self.worker is not None

