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


def _offer_restore(config, reason: str) -> bool:
    """No arranque: propõe repor a cópia de segurança válida mais recente. Devolve True se repôs."""
    from PySide6.QtWidgets import QMessageBox

    from .services import backups
    from .ui.restore_dialog import RestoreDialog
    if backups.latest_valid(config) is None:
        return False
    if QMessageBox.question(None, "Knowledge Hub", reason + "\n\nExistem cópias de segurança verificadas. "
                            "Pretende escolher uma para repor?") != QMessageBox.Yes:
        return False
    dlg = RestoreDialog(config, None, reason=reason, quit_after=False)
    return dlg.exec() == RestoreDialog.Accepted and dlg.restored is not None


def main(argv=None) -> int:
    multiprocessing.freeze_support()
    args = sys.argv[1:] if argv is None else list(argv)[1:]
    if "--autoteste" in args:  # sem interface gráfica; ver knowledge_hub.selftest
        from . import selftest
        return selftest.main(args)
    if "--versao" in args:
        from . import __version__
        if sys.stdout is not None:
            print(__version__)
        return 0
    from . import security
    from .config import Config

    config = Config()
    if config.settings.block_network:
        security.install_network_guard()
    setup_logging(config)
    from . import tempfiles
    tempfiles.use_for_process(config.tmp_dir)  # temporários na área da aplicação, restos antigos eliminados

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
    from .services import backups
    problems = backups.database_problems(config.db_path)
    if problems and not _offer_restore(config, "A base de dados local parece danificada: " + "; ".join(problems)):
        QMessageBox.warning(None, "Knowledge Hub", "A aplicação vai tentar abrir a base de dados atual. Pode "
                            "repor uma cópia de segurança mais tarde em Processamento e erros.")
    try:
        ctx = AppContext(config)
    except Exception as e:  # noqa: BLE001
        if _offer_restore(config, f"Não foi possível abrir a base de dados local: {e}"):
            try:
                ctx = AppContext(config)
            except Exception as e2:  # noqa: BLE001
                QMessageBox.critical(None, "Knowledge Hub", f"Não foi possível abrir a base de dados local:\n{e2}")
                return 1
        else:
            QMessageBox.critical(None, "Knowledge Hub", f"Não foi possível abrir a base de dados local:\n{e}")
            return 1
    interrupted = db.mark_interrupted_runs(ctx.conn)
    win = MainWindow(ctx)
    win.show()
    from .indexing.analysis import ANALYSIS_VERSION
    old = ctx.conn.execute("SELECT COUNT(*) FROM documents WHERE COALESCE(analysis_version,0) < ?",
                           (ANALYSIS_VERSION,)).fetchone()[0]
    if old and QMessageBox.question(
            win, "Nova versão da análise",
            f"{old} documento(s) foram analisados por uma versão anterior. Para aplicar a nova classificação e "
            "a nova pesquisa, é necessário reindexar (os ficheiros originais não são alterados).\n\n"
            "Pretende reindexar agora?") == QMessageBox.Yes:
        ctx.service.force_reindex()
        ctx.navigate.emit("biblioteca:resume")
    pending = ctx.conn.execute("SELECT COUNT(*) FROM files WHERE status='pendente'").fetchone()[0]
    if interrupted and pending:
        if QMessageBox.question(win, "Indexação interrompida",
                                f"A última indexação foi interrompida. Ficaram {pending} ficheiro(s) por processar.\n\n"
                                "Pretende retomá-la agora?") == QMessageBox.Yes:
            ctx.navigate.emit("biblioteca:resume")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
