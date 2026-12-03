"""Teste de fumo da interface (sem ecrã): construção das páginas, pesquisa, detalhe e análise."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    a = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    yield a


def test_janela_principal_pesquisa_e_detalhe(app, indexed, tmp_path):
    from knowledge_hub.ui.common import AppContext
    from knowledge_hub.ui.detail import DetailDialog
    from knowledge_hub.ui.main_window import NAV, MainWindow

    ctx = AppContext(indexed["config"])
    w = MainWindow(ctx)
    for key, _, _ in NAV:
        w.go(key)
        app.processEvents()
    home = w.pages["inicio"]
    assert home.c_found.value.text() != "0" and home.c_comments.value.text() != "0"
    assert home.ch_themes.items and home.ch_years.items
    assert "Estado geral" in home.state.text()
    lib = w.pages["biblioteca"]
    w.go("biblioteca")
    assert lib.folders.rowCount() == 4 and lib.files.rowCount() > 0
    ctx.search_requested.emit({"text": "partilha de espectro"})
    app.processEvents()
    sp = w.pages["pesquisa"]
    assert sp.results.count() >= 1
    sp.results.setCurrentRow(0)
    app.processEvents()
    text = sp.detail.toPlainText()
    assert "Caminho completo" in text and "Justificação da correspondência" in text
    assert all(b.isEnabled() for b in sp.actions)
    dlg = DetailDialog(ctx, sp.current)
    assert "Nome do documento" in dlg.view.toPlainText()
    dlg.close()
    QtWidgets.QApplication.clipboard().clear()
    sp.actions[2].click()
    assert "Documento:" in QtWidgets.QApplication.clipboard().text()
    ctx.search_requested.emit({"text": "", "theme": "cabos_submarinos"})
    app.processEvents()
    assert sp.results.count() >= 1
    from knowledge_hub.ui.detail import ROLE
    sp.clear_filters()
    sp.f_inst.setChecked(True)
    sp.run()
    assert sp.results.count() >= 1
    assert all(sp.results.item(i).data(ROLE).is_institutional for i in range(sp.results.count()))
    # proveniência: gráfico no painel e filtro na pesquisa
    assert home.ch_prov.items
    ctx.search_requested.emit({"text": "", "provenance": "Contributo individual"})
    app.processEvents()
    assert sp.f_prov.currentData() == "Contributo individual" and sp.results.count() >= 1
    assert all(sp.results.item(i).data(ROLE).provenance == "Contributo individual" for i in range(sp.results.count()))
    sp.results.setCurrentRow(0)
    app.processEvents()
    assert "Proveniência do documento" in sp.detail.toPlainText()
    inst = w.pages["institucionais"]
    w.go("institucionais")
    assert inst.table.rowCount() >= 5
    an = w.pages["analise"]
    from knowledge_hub.demo.ooxml_builders import build_docx
    p = tmp_path / "nova_consulta.docx"
    p.write_bytes(build_docx(blocks=[("p", ["[EXEMPLO FICTÍCIO] Consulta sobre agentes de IA e sandboxes de IA."])]))
    an.analyse(str(p))
    assert an.results.count() >= 1 and "Agentes de IA" in an.summary.toPlainText()
    w.close()


def test_editor_de_temas_cria_edita_e_remove(app, tmp_path, monkeypatch):
    from knowledge_hub.config import Config
    from knowledge_hub.ui import page_admin
    from knowledge_hub.ui.common import AppContext

    cfg = Config(tmp_path / "home")
    ctx = AppContext(cfg)
    page = page_admin.ThemesPage(ctx)
    page.refresh()
    n0 = page.tree.topLevelItemCount()
    answers = iter([("Redes quânticas de teste", True), ("redes quânticas de teste; quantum test networks", True)])
    monkeypatch.setattr(page_admin.QInputDialog, "getText", staticmethod(lambda *a, **k: next(answers)))
    page.new_theme()
    assert page.tree.topLevelItemCount() == n0 + 1
    tax = cfg.load_taxonomy()
    new = next(t for t in tax["themes"] if t["label"] == "Redes quânticas de teste")
    assert new["concepts"] == [["redes quânticas de teste", "quantum test networks"]]
    # novo conceito no tema selecionado
    item = next(page.tree.topLevelItem(i) for i in range(page.tree.topLevelItemCount())
                if page.tree.topLevelItem(i).data(0, 0x0100) == new["id"])
    page.tree.setCurrentItem(item)
    monkeypatch.setattr(page_admin.QInputDialog, "getText", staticmethod(lambda *a, **k: ("QKD de teste; test QKD", True)))
    page.new_concept()
    assert ["QKD de teste", "test QKD"] in next(t for t in cfg.load_taxonomy()["themes"] if t["id"] == new["id"])["concepts"]
    # editar o conceito (lista vazia remove-o)
    item = next(page.tree.topLevelItem(i) for i in range(page.tree.topLevelItemCount())
                if page.tree.topLevelItem(i).data(0, 0x0100) == new["id"])
    page.tree.setCurrentItem(item.child(1))
    monkeypatch.setattr(page_admin.QInputDialog, "getText", staticmethod(lambda *a, **k: ("QKD editado", True)))
    page.edit_item()
    assert ["QKD editado"] in next(t for t in cfg.load_taxonomy()["themes"] if t["id"] == new["id"])["concepts"]
    # remover o tema
    item = next(page.tree.topLevelItem(i) for i in range(page.tree.topLevelItemCount())
                if page.tree.topLevelItem(i).data(0, 0x0100) == new["id"])
    page.tree.setCurrentItem(item)
    monkeypatch.setattr(page_admin, "ask", lambda *a, **k: True)
    page.remove_item()
    assert all(t["id"] != new["id"] for t in cfg.load_taxonomy()["themes"])
    assert cfg.taxonomy_path.read_text("utf-8").startswith("# Taxonomia")


def test_paginas_novas_pesquisa_documentos_fichas(app, bench):
    from knowledge_hub.ui.common import AppContext
    from knowledge_hub.ui.main_window import MainWindow

    ctx = AppContext(bench["config"])
    w = MainWindow(ctx)
    ctx.search_requested.emit({"text": "drones"})
    app.processEvents()
    sp = w.pages["pesquisa"]
    assert sp.results.count() >= 1 and "proximidade" in sp.strategy.text()
    assert sp.docs.count() >= 1 and sp.tabs.tabText(1).startswith("Documentos")
    sp.docs.setCurrentRow(0)
    assert "Porque aparece" in sp.detail.toPlainText()
    sp.results.setCurrentRow(0)
    w.go("fichas")
    sh = w.pages["fichas"]
    sh.theme.setCurrentIndex(sh.theme.findData("espectro"))
    assert sh.list.count() >= 1 and "não representa uma posição institucional" in sh.info.toPlainText()
    ctx.search_requested.emit({"text": "BoR (24) 123"})
    app.processEvents()
    sp.results.setCurrentRow(0)
    assert "Documentos relacionados" in sp.detail.toPlainText()
    w.close()


def test_botao_biblioteca_de_demonstracao(app, tmp_path, monkeypatch):
    """O botão da biblioteca de demonstração cria os documentos fictícios e acrescenta as três pastas."""
    from knowledge_hub.config import Config
    from knowledge_hub.ui import main_window as mw
    from knowledge_hub.ui.common import AppContext

    cfg = Config(tmp_path / "home")
    ctx = AppContext(cfg)
    w = mw.MainWindow(ctx)
    lib = w.pages["biblioteca"]
    started = []
    monkeypatch.setattr(mw.QFileDialog, "getExistingDirectory", lambda *a, **k: str(tmp_path / "demo"))
    monkeypatch.setattr(mw, "ask", lambda *a, **k: True)
    monkeypatch.setattr(mw, "info", lambda *a, **k: None)
    monkeypatch.setattr(lib, "start", lambda *a, **k: started.append(True))
    (tmp_path / "demo").mkdir()
    lib.b_demo.click()
    app.processEvents()
    assert len(ctx.library.folders()) == 3 and started
    assert (tmp_path / "demo" / "EXEMPLO_Biblioteca").is_dir()
