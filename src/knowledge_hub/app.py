"""Ponto de entrada da aplicação de ambiente de trabalho."""
from __future__ import annotations

import logging
import multiprocessing
import sys
from logging.handlers import RotatingFileHandler


def setup_logging(config) -> None:
    """Registo local (sem conteúdo dos documentos; apenas caminhos e erros)."""
    handler = RotatingFileHandler(config.logs_dir / "knowledge_hub.log", maxBytes=2_000_000, backupCount=3,
                                  encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger("knowledge_hub")
    root.setLevel(logging.INFO)
    root.addHandler(handler)


def main(argv=None) -> int:
    multiprocessing.freeze_support()
    from . import security
    from .config import Config

    config = Config()
    if config.settings.block_network:
        security.install_network_guard()
    setup_logging(config)

    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication, QMessageBox

    from .storage import db
    from .ui.common import AppContext
    from .ui.main_window import MainWindow
    from .ui.theme import stylesheet

    app = QApplication(sys.argv if argv is None else argv)
    app.setApplicationName("Knowledge Hub")
    font = QFont("Segoe UI" if sys.platform == "win32" else app.font().family())
    font.setPointSize(config.settings.font_point_size)
    app.setFont(font)
    app.setStyleSheet(stylesheet(config.settings.font_point_size))
    try:
        ctx = AppContext(config)
    except Exception as e:  # noqa: BLE001
        QMessageBox.critical(None, "Knowledge Hub", f"Não foi possível abrir a base de dados local:\n{e}")
        return 1
    interrupted = db.mark_interrupted_runs(ctx.conn)
    win = MainWindow(ctx)
    win.show()
    pending = ctx.conn.execute("SELECT COUNT(*) FROM files WHERE status='pendente'").fetchone()[0]
    if interrupted and pending:
        if QMessageBox.question(win, "Indexação interrompida",
                                f"A última indexação foi interrompida. Ficaram {pending} ficheiro(s) por processar.\n\n"
                                "Pretende retomá-la agora?") == QMessageBox.Yes:
            ctx.navigate.emit("biblioteca:resume")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
