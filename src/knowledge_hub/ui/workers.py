"""Execução da indexação em segundo plano, sem bloquear a interface."""
from __future__ import annotations

import threading
import traceback

from PySide6.QtCore import QThread, Signal

from ..indexing.service import IndexService


class IndexWorker(QThread):
    progress = Signal(str, int, int, str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, service: IndexService, *, folder_ids=None, scan: bool = True, parent=None):
        super().__init__(parent)
        self.service = service
        self.folder_ids = folder_ids
        self.scan = scan
        self.cancel_event = threading.Event()

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        try:
            report = self.service.run(self.folder_ids, scan=self.scan, cancel=self.cancel_event,
                                      progress=lambda *a: self.progress.emit(*a))
            self.done.emit(report)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(f"{type(e).__name__}: {e}\n\n{traceback.format_exc(limit=3)}")
