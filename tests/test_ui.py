"""Teste de fumo da interface (sem ecrã): construção das páginas, pesquisa e detalhe."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    a = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    yield a


def test_janela_principal_pesquisa_e_detalhe(app, indexed):
    from knowledge_hub.ui.common import AppContext
    from knowledge_hub.ui.main_window import NAV, MainWindow

    ctx = AppContext(indexed["config"])
    w = MainWindow(ctx)
    for key, _, _ in NAV:
        w.go(key)
        app.processEvents()
    assert w.pages["inicio"].c_docs.value.text() != "0"
    lib = w.pages["biblioteca"]
    w.go("biblioteca")
    assert lib.folders.rowCount() == 4 and lib.files.rowCount() > 0
    ctx.search_requested.emit({"text": "partilha de espectro"})
    app.processEvents()
    sp = w.pages["pesquisa"]
    assert sp.results.count() >= 1
    sp.results.setCurrentRow(0)
    app.processEvents()
    html = sp.detail.toPlainText()
    assert "Caminho completo" in html and "Porque é relevante" in html
    assert sp.b_open.isEnabled()
    sp.copy_quote()
    assert "Documento:" in QtWidgets.QApplication.clipboard().text()
    ctx.search_requested.emit({"text": "", "theme": "cabos_submarinos"})
    app.processEvents()
    assert sp.results.count() >= 1
    w.close()
