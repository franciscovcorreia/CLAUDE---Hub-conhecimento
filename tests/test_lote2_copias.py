"""Lote 2: cópias de segurança com configurações e reposição guiada."""
import os
import sqlite3

import pytest

from knowledge_hub.config import Config
from knowledge_hub.services import backups
from knowledge_hub.storage import db


def _setup(tmp_path):
    cfg = Config(tmp_path / "home")
    conn = db.connect(cfg.db_path)
    conn.execute("INSERT INTO documents(id, sha256, title) VALUES (1, 'h1', 'Documento A')")
    return cfg, conn


def test_copia_inclui_configuracoes_e_e_verificada(tmp_path):
    cfg, conn = _setup(tmp_path)
    p = backups.create(cfg, conn)
    assert p.exists() and p.with_suffix(".config.zip").exists()
    b = backups.verify(p)
    assert b.ok and b.documents == 1 and b.has_config and b.schema_version == str(db.SCHEMA_VERSION)
    conn.close()


def test_copia_danificada_e_recusada(tmp_path):
    cfg, conn = _setup(tmp_path)
    p = backups.create(cfg, conn)
    data = bytearray(p.read_bytes())
    data[100:4000] = b"\x00" * 3900
    p.write_bytes(bytes(data))
    assert not backups.verify(p).ok
    with pytest.raises(ValueError):
        backups.restore(cfg, p)
    conn.close()


def test_reposicao_guarda_estado_atual_e_repoe(tmp_path):
    cfg, conn = _setup(tmp_path)
    p = backups.create(cfg, conn)
    authors = cfg.load_authors()
    conn.execute("INSERT INTO documents(id, sha256, title) VALUES (2, 'h2', 'Documento B')")
    cfg.save_authors(authors[:1])
    rep = backups.restore(cfg, p, restore_config=True, close=conn.close)
    assert rep.safety_copy and rep.safety_copy.exists() and rep.config_restored
    c2 = db.connect(cfg.db_path)
    assert [r[0] for r in c2.execute("SELECT title FROM documents")] == ["Documento A"]
    c2.close()
    assert len(cfg.load_authors()) == len(authors)
    safety = sqlite3.connect(rep.safety_copy)
    assert safety.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 2  # estado anterior preservado
    safety.close()


def test_reposicao_a_partir_de_base_danificada(tmp_path):
    cfg, conn = _setup(tmp_path)
    p = backups.create(cfg, conn)
    conn.close()
    for suf in ("-wal", "-shm"):
        w = str(cfg.db_path) + suf
        if os.path.exists(w):
            os.remove(w)
    cfg.db_path.write_bytes(b"isto nao e uma base de dados" * 100)
    assert backups.database_problems(cfg.db_path)
    assert backups.latest_valid(cfg).path == p
    rep = backups.restore(cfg, p)
    assert rep.safety_copy.exists()  # ficheiro danificado guardado tal como estava
    assert not backups.database_problems(cfg.db_path)


def test_zip_de_configuracao_nao_escreve_fora_da_area(tmp_path):
    import zipfile
    cfg, conn = _setup(tmp_path)
    p = backups.create(cfg, conn)
    with zipfile.ZipFile(p.with_suffix(".config.zip"), "a") as z:
        z.writestr("../fora.txt", "x")
        z.writestr("config/../../fora2.yaml", "x")
    backups.restore(cfg, p, close=conn.close)
    assert not (tmp_path / "fora.txt").exists() and not (tmp_path / "fora2.yaml").exists()


def test_rotacao_mantem_copias_anteriores_a_reposicao(tmp_path):
    cfg, conn = _setup(tmp_path)
    cfg.settings.backups_to_keep = 2
    first = backups.create(cfg, conn)
    rep = backups.restore(cfg, first, close=conn.close)
    conn = db.connect(cfg.db_path)
    for _ in range(3):
        backups.create(cfg, conn)
    names = [b.path.name for b in backups.list_backups(cfg)]
    assert rep.safety_copy.name in names
    assert len([n for n in names if "antes_da_reposicao" not in n]) == 2
    conn.close()


def test_dialogo_de_reposicao(tmp_path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from knowledge_hub.ui.restore_dialog import RestoreDialog
    cfg, conn = _setup(tmp_path)
    backups.create(cfg, conn)
    conn.execute("DELETE FROM documents")
    dlg = RestoreDialog(cfg, conn.close, quit_after=False)
    assert dlg.list.count() == 1 and dlg.b_ok.isEnabled()
    dlg.do_restore(confirm=False)
    assert dlg.restored is not None
    c2 = db.connect(cfg.db_path)
    assert c2.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 1
    c2.close()
