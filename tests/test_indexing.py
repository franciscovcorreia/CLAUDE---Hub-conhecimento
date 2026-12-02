"""Indexação incremental, deduplicação, retoma, integridade e cópias de segurança."""
import os
import threading
import time

from knowledge_hub.config import Config
from knowledge_hub.core.authors import AuthorRegistry
from knowledge_hub.indexing.library import Library
from knowledge_hub.indexing.service import IndexService, reapply_authors, set_classification_override
from knowledge_hub.storage import db


def test_deduplicacao_preserva_todas_as_localizacoes(config, conn, tmp_path, tree_factory):
    content = "Contributo sobre cabos submarinos. " * 5
    tree_factory(tmp_path / "R", {"v1/nota.txt": content, "copia/nota (1).txt": content, "outra.txt": "diferente"})
    Library(conn).add_folder(str(tmp_path / "R"))
    r = IndexService(config).run()
    assert r.indexed + r.reused == 3
    assert conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 2
    doc = conn.execute("SELECT document_id, COUNT(*) n FROM files GROUP BY document_id HAVING n=2").fetchone()
    assert doc is not None
    paths = {x[0] for x in conn.execute("SELECT path FROM files WHERE document_id=?", (doc[0],))}
    assert paths == {str(tmp_path / "R" / "v1" / "nota.txt"), str(tmp_path / "R" / "copia" / "nota (1).txt")}


def test_incremental_apenas_reprocessa_alterados(config, conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "R", {"a.txt": "alfa 5G", "b.txt": "beta"})
    Library(conn).add_folder(str(tmp_path / "R"))
    svc = IndexService(config)
    r1 = svc.run()
    assert r1.indexed == 2
    r2 = svc.run()
    assert r2.total_pending == 0 and r2.scan["unchanged"] == 2
    time.sleep(0.05)
    p = tmp_path / "R" / "a.txt"
    p.write_text("alfa 6G alterado", encoding="utf-8")
    os.utime(p, (time.time() + 5, time.time() + 5))
    r3 = svc.run()
    assert r3.scan["changed"] == 1 and r3.indexed == 1
    texts = [x[0] for x in conn.execute("SELECT text FROM segments")]
    assert "alfa 6G alterado" in texts and "alfa 5G" not in texts


def test_ficheiro_apagado_sai_do_indice(config, conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "R", {"a.txt": "alfa", "b.txt": "beta"})
    Library(conn).add_folder(str(tmp_path / "R"))
    svc = IndexService(config)
    svc.run()
    os.remove(tmp_path / "R" / "a.txt")
    svc.run()
    assert [x[0] for x in conn.execute("SELECT name FROM files")] == ["b.txt"]
    assert conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 1
    assert db.integrity_report(conn) == []


def test_retomar_indexacao_interrompida(config, conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "R", {f"f{i:02d}.txt": f"documento {i} sobre espectro" for i in range(20)})
    Library(conn).add_folder(str(tmp_path / "R"))
    svc = IndexService(config)
    ev = threading.Event()

    def progress(phase, done, total, msg):
        if phase == "indexação" and done >= 5:
            ev.set()

    r1 = svc.run(progress=progress, cancel=ev)
    assert r1.cancelled
    pend = conn.execute("SELECT COUNT(*) FROM files WHERE status='pendente'").fetchone()[0]
    assert 0 < pend < 20
    r2 = svc.resume()
    assert r2.indexed == pend
    assert conn.execute("SELECT COUNT(*) FROM files WHERE status='indexado'").fetchone()[0] == 20


def test_execucao_interrompida_marcada_no_arranque(config, conn):
    conn.execute("INSERT INTO runs(kind, started_at, status) VALUES ('atualização', '2026-01-01', 'em curso')")
    assert db.mark_interrupted_runs(conn) == 1
    assert conn.execute("SELECT status FROM runs").fetchone()[0] == "interrompida"


def test_erros_de_leitura_registados(config, conn, tmp_path):
    (tmp_path / "R").mkdir()
    (tmp_path / "R" / "mau.docx").write_bytes(b"nao e zip")
    (tmp_path / "R" / "mau.pdf").write_bytes(b"%PDF-1.4 lixo")
    (tmp_path / "R" / "bom.txt").write_text("ok 5G", encoding="utf-8")
    Library(conn).add_folder(str(tmp_path / "R"))
    r = IndexService(config).run()
    assert r.errors == 2 and r.indexed == 1
    st = dict(conn.execute("SELECT name, status FROM files").fetchall())
    assert st == {"mau.docx": "erro", "mau.pdf": "erro", "bom.txt": "indexado"}
    assert conn.execute("SELECT COUNT(*) FROM errors WHERE stage='extração'").fetchone()[0] == 2
    assert IndexService(config).retry_errors() == 2


def test_limite_de_tamanho(config, conn, tmp_path):
    (tmp_path / "R").mkdir()
    (tmp_path / "R" / "grande.txt").write_bytes(b"a" * (2 * 1024 * 1024))
    config.settings.max_file_mb = 1
    Library(conn).add_folder(str(tmp_path / "R"))
    r = IndexService(config).run()
    assert r.skipped == 1
    assert conn.execute("SELECT status FROM files").fetchone()[0] == "ignorado"


def test_integridade_e_fts_apos_varias_operacoes(indexed):
    conn = indexed["conn"]
    assert db.integrity_report(conn) == []
    n_seg = conn.execute("SELECT COUNT(*) FROM segments").fetchone()[0]
    n_fts = conn.execute("SELECT COUNT(*) FROM segments_fts").fetchone()[0]
    assert n_seg == n_fts > 0


def test_copia_de_seguranca(config, conn, tmp_path, tree_factory):
    tree_factory(tmp_path / "R", {"a.txt": "alfa"})
    Library(conn).add_folder(str(tmp_path / "R"))
    IndexService(config).run()
    paths = [db.backup(conn, config.backups_dir, keep=2) for _ in range(3)]
    kept = sorted(config.backups_dir.glob("*.sqlite3"))
    assert len(kept) == 2 and paths[-1] in kept
    b = db.connect(paths[-1])
    assert b.execute("SELECT COUNT(*) FROM files").fetchone()[0] == 1
    b.close()


def test_processos_paralelos(tmp_path, tree_factory):
    cfg = Config(tmp_path / "h")
    cfg.settings.workers = 3
    cfg.settings.backup_before_indexing = False
    tree_factory(tmp_path / "R", {f"f{i}.txt": f"texto {i} sobre drones" for i in range(12)})
    c = db.connect(cfg.db_path)
    Library(c).add_folder(str(tmp_path / "R"))
    r = IndexService(cfg).run()
    assert r.indexed == 12 and r.errors == 0
    c.close()


def test_anexos_de_email_indexados(indexed):
    conn = indexed["conn"]
    rows = conn.execute("SELECT attachment_name, parent_id FROM documents WHERE parent_id IS NOT NULL").fetchall()
    names = {r[0] for r in rows}
    assert {"EXEMPLO_Nota_Cabos_Submarinos.docx", "EXEMPLO_lista_data_centres.txt"} <= names


def test_reaplicar_lista_de_autores(indexed, tmp_path):
    conn = indexed["conn"]
    cfg = indexed["config"]
    before = conn.execute("SELECT COUNT(*) FROM segments WHERE author_id='laura_henriques'").fetchone()[0]
    assert before > 0
    reduced = [a for a in cfg.load_authors() if a["id"] != "laura_henriques"]
    reapply_authors(conn, AuthorRegistry(reduced, cfg.settings.generic_author_names))
    assert conn.execute("SELECT COUNT(*) FROM segments WHERE author_id='laura_henriques'").fetchone()[0] == 0
    vis = conn.execute("SELECT visibility FROM segments WHERE author_raw='Laura Henriques' LIMIT 1").fetchone()[0]
    assert vis == "oculto"
    reapply_authors(conn, AuthorRegistry(cfg.load_authors(), cfg.settings.generic_author_names))
    assert conn.execute("SELECT COUNT(*) FROM segments WHERE author_id='laura_henriques'").fetchone()[0] == before


def test_confirmar_e_rejeitar_classificacao_manual(indexed):
    conn = indexed["conn"]
    doc = conn.execute("SELECT id FROM documents WHERE title LIKE 'Contributo DGII-GIN%'").fetchone()[0]
    inst = lambda: conn.execute("SELECT is_institutional FROM documents WHERE id=?", (doc,)).fetchone()[0]  # noqa: E731
    vis = lambda: {r[0] for r in conn.execute("SELECT visibility FROM segments WHERE document_id=? AND kind='corpo'", (doc,))}  # noqa: E731
    assert inst() == 1 and vis() == {"institucional"}
    set_classification_override(conn, doc, "rejeitado")
    assert inst() == 0 and vis() == {"oculto"}
    set_classification_override(conn, doc, "confirmado")
    assert inst() == 1 and vis() == {"institucional"}
