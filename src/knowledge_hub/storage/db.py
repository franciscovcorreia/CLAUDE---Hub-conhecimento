"""Base de dados local SQLite com pesquisa de texto integral FTS5."""
from __future__ import annotations

import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path

SCHEMA_VERSION = 4

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS folders (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL,
    path_key TEXT NOT NULL UNIQUE,
    enabled INTEGER NOT NULL DEFAULT 1,
    added_at TEXT NOT NULL,
    last_scan_at TEXT,
    last_status TEXT DEFAULT 'por indexar'
);

CREATE TABLE IF NOT EXISTS folder_exclusions (
    id INTEGER PRIMARY KEY,
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    path_key TEXT NOT NULL,
    UNIQUE(folder_id, path_key)
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    sha256 TEXT NOT NULL,
    parent_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    attachment_name TEXT,
    size INTEGER, ext TEXT, family TEXT,
    title TEXT, meta_author TEXT, meta_last_modified_by TEXT, meta_company TEXT,
    meta_subject TEXT, meta_keywords TEXT,
    created_at TEXT, modified_at TEXT,
    language TEXT, page_count INTEGER, word_count INTEGER,
    extractor TEXT, extraction_status TEXT, extraction_notes TEXT,
    author_id TEXT, author_status TEXT, author_method TEXT,
    labels TEXT, doc_kind TEXT, class_score REAL, class_confidence TEXT,
    class_evidence TEXT, is_institutional INTEGER NOT NULL DEFAULT 0,
    class_override TEXT,
    indexed_at TEXT, analysis_version INTEGER
);
CREATE INDEX IF NOT EXISTS ix_documents_sha ON documents(sha256);
CREATE INDEX IF NOT EXISTS ix_documents_parent ON documents(parent_id);

CREATE TABLE IF NOT EXISTS document_labels (
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    PRIMARY KEY(document_id, label)
);

CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL,
    path_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    ext TEXT NOT NULL,
    size INTEGER, mtime REAL, sha256 TEXT,
    document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'pendente',
    error TEXT,
    first_seen TEXT, last_seen TEXT, indexed_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_files_doc ON files(document_id);
CREATE INDEX IF NOT EXISTS ix_files_status ON files(status);

CREATE TABLE IF NOT EXISTS file_folders (
    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    PRIMARY KEY(file_id, folder_id)
);
CREATE INDEX IF NOT EXISTS ix_file_folders_folder ON file_folders(folder_id);

CREATE TABLE IF NOT EXISTS segments (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL,
    kind TEXT NOT NULL,
    text TEXT NOT NULL DEFAULT '',
    anchor_text TEXT NOT NULL DEFAULT '',
    heading TEXT NOT NULL DEFAULT '',
    stems TEXT NOT NULL DEFAULT '',
    text_hash TEXT,
    author_raw TEXT, author_role TEXT,
    author_id TEXT, author_status TEXT, author_method TEXT,
    date TEXT,
    page INTEGER, page_approx INTEGER DEFAULT 0,
    slide INTEGER, sheet TEXT, cell TEXT,
    location TEXT, ref TEXT, parent_id INTEGER,
    base_relevance INTEGER DEFAULT 0, relevance INTEGER DEFAULT 0,
    visibility TEXT NOT NULL DEFAULT 'oculto',
    extra TEXT
);
CREATE INDEX IF NOT EXISTS ix_segments_doc ON segments(document_id);
CREATE INDEX IF NOT EXISTS ix_segments_author ON segments(author_id);
CREATE INDEX IF NOT EXISTS ix_segments_raw ON segments(author_raw);
CREATE INDEX IF NOT EXISTS ix_segments_vis ON segments(visibility);
CREATE INDEX IF NOT EXISTS ix_segments_hash ON segments(text_hash);

CREATE VIRTUAL TABLE IF NOT EXISTS segments_fts USING fts5(
    text, anchor_text, heading, stems,
    content='segments', content_rowid='id',
    tokenize="unicode61 remove_diacritics 2"
);

CREATE TRIGGER IF NOT EXISTS segments_ai AFTER INSERT ON segments BEGIN
    INSERT INTO segments_fts(rowid, text, anchor_text, heading, stems)
    VALUES (new.id, new.text, new.anchor_text, new.heading, new.stems);
END;
CREATE TRIGGER IF NOT EXISTS segments_ad AFTER DELETE ON segments BEGIN
    INSERT INTO segments_fts(segments_fts, rowid, text, anchor_text, heading, stems)
    VALUES ('delete', old.id, old.text, old.anchor_text, old.heading, old.stems);
END;
CREATE TRIGGER IF NOT EXISTS segments_au AFTER UPDATE OF text, anchor_text, heading, stems ON segments BEGIN
    INSERT INTO segments_fts(segments_fts, rowid, text, anchor_text, heading, stems)
    VALUES ('delete', old.id, old.text, old.anchor_text, old.heading, old.stems);
    INSERT INTO segments_fts(rowid, text, anchor_text, heading, stems)
    VALUES (new.id, new.text, new.anchor_text, new.heading, new.stems);
END;

CREATE TABLE IF NOT EXISTS segment_themes (
    segment_id INTEGER NOT NULL REFERENCES segments(id) ON DELETE CASCADE,
    theme_id TEXT NOT NULL,
    score INTEGER NOT NULL,
    terms TEXT,
    PRIMARY KEY(segment_id, theme_id)
);
CREATE INDEX IF NOT EXISTS ix_segment_themes_theme ON segment_themes(theme_id);

CREATE TABLE IF NOT EXISTS segment_entities (
    segment_id INTEGER NOT NULL REFERENCES segments(id) ON DELETE CASCADE,
    entity TEXT NOT NULL,
    PRIMARY KEY(segment_id, entity)
);
CREATE INDEX IF NOT EXISTS ix_segment_entities_entity ON segment_entities(entity);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    stats TEXT
);

CREATE TABLE IF NOT EXISTS errors (
    id INTEGER PRIMARY KEY,
    run_id INTEGER,
    path TEXT,
    stage TEXT,
    message TEXT,
    created_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_errors_path ON errors(path);

CREATE TABLE IF NOT EXISTS term_suggestions (
    id INTEGER PRIMARY KEY,
    term TEXT NOT NULL,
    term_key TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT 'tema',
    count INTEGER NOT NULL DEFAULT 0,
    doc_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pendente',
    theme_id TEXT,
    example TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS classification_overrides (
    sha256 TEXT PRIMARY KEY,
    decision TEXT NOT NULL,
    note TEXT,
    updated_at TEXT
);
"""


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def path_key(path: str) -> str:
    return os.path.normcase(os.path.normpath(os.path.abspath(path)))


def connect(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=60, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA busy_timeout = 60000")
    init_schema(conn)
    return conn


def fts5_available() -> bool:
    try:
        c = sqlite3.connect(":memory:")
        c.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        c.close()
        return True
    except sqlite3.OperationalError:
        return False


def init_schema(conn: sqlite3.Connection) -> None:
    if not fts5_available():
        raise RuntimeError("A versão do SQLite incluída no Python não suporta FTS5.")
    conn.executescript(SCHEMA)
    conn.execute("INSERT OR IGNORE INTO meta(key, value) VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
    migrate(conn)


MIGRATIONS = {
    # versão 2: relações entre mensagens de correio
    2: [("documents", "thread_key", "TEXT"), ("documents", "message_id", "TEXT")],
    # versão 3: explicação da classificação, categorias documentais e tipo de autor (pessoa/grupo)
    3: [("documents", "class_explanation", "TEXT"), ("documents", "class_categories", "TEXT"),
        ("segments", "author_kind", "TEXT")],
    # versão 4: proveniência do documento (individual, coletivo, institucional GIN/DGII-GIN, …)
    4: [("documents", "provenance", "TEXT")],
}

# Designações e categorias retiradas na versão 0.4.0 (GIM e CIG nunca foram designações da equipa; as consultas
# públicas deixaram de ser categoria privilegiada).
RETIRED_LABELS = ("GIM", "CIG", "tipo:resposta_consulta", "tipo:consulta_publica", "cat:GIM", "cat:CIG",
                  "cat:Consulta pública")


def migrate_nomenclature(conn: sqlite3.Connection) -> int:
    """Remove classificações com designações retiradas de índices criados por versões anteriores.

    Não altera documentos nem citações. Um documento que só era institucional por causa de GIM ou CIG deixa de
    o ser (salvo confirmação manual); a nova classificação completa é aplicada na reindexação.
    """
    ph = ",".join("?" * len(RETIRED_LABELS))
    cur = conn.execute(f"DELETE FROM document_labels WHERE label IN ({ph})", RETIRED_LABELS)
    conn.execute(
        "UPDATE documents SET is_institutional=0, class_confidence='não confirmada' WHERE is_institutional=1 "
        "AND COALESCE(class_override,'') != 'confirmado' AND id NOT IN (SELECT document_id FROM document_labels "
        "WHERE label IN ('GIN','DGII-GIN'))")
    conn.execute("DELETE FROM document_labels WHERE label='institucional' AND document_id IN "
                 "(SELECT id FROM documents WHERE is_institutional=0)")
    for r in conn.execute("SELECT id, labels FROM documents WHERE labels LIKE '%GIM%' OR labels LIKE '%CIG%'").fetchall():
        import json as _json
        labels = [x for x in _json.loads(r[1] or "[]") if x not in ("GIM", "CIG")]
        conn.execute("UPDATE documents SET labels=? WHERE id=?", (_json.dumps(labels), r[0]))
    return cur.rowcount


def migrate(conn: sqlite3.Connection) -> None:
    """Acrescenta colunas novas a bases de dados criadas por versões anteriores (sem perda de dados)."""
    for _version, cols in sorted(MIGRATIONS.items()):
        for table, col, ctype in cols:
            existing = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
            if col not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ctype}")
    conn.execute("CREATE INDEX IF NOT EXISTS ix_documents_thread ON documents(thread_key)")
    old = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
    if old and int(old[0]) < 4:
        migrate_nomenclature(conn)
    conn.execute("""CREATE TABLE IF NOT EXISTS search_audit (
        id INTEGER PRIMARY KEY, created_at TEXT, query TEXT, filters TEXT, strategy TEXT,
        direct_count INTEGER, expanded_count INTEGER)""")
    conn.execute("UPDATE meta SET value=? WHERE key='schema_version'", (str(SCHEMA_VERSION),))


def mark_interrupted_runs(conn: sqlite3.Connection) -> int:
    """No arranque: indexações que ficaram a meio (programa fechado ou falha) passam a "interrompida"."""
    cur = conn.execute("UPDATE runs SET status='interrompida', finished_at=? WHERE status='em curso'", (now_iso(),))
    return cur.rowcount


class transaction:
    """Transação explícita (a ligação usa modo autocommit)."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def __enter__(self):
        self.conn.execute("BEGIN IMMEDIATE")
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.conn.execute("COMMIT")
        else:
            self.conn.execute("ROLLBACK")
        return False


def integrity_report(conn: sqlite3.Connection) -> list[str]:
    """Verificação de integridade da base de dados e do índice de texto."""
    problems = []
    res = [r[0] for r in conn.execute("PRAGMA integrity_check").fetchall()]
    if res != ["ok"]:
        problems.extend(res)
    fk = conn.execute("PRAGMA foreign_key_check").fetchall()
    if fk:
        problems.append(f"{len(fk)} violação(ões) de chaves estrangeiras")
    try:
        conn.execute("INSERT INTO segments_fts(segments_fts, rank) VALUES ('integrity-check', 1)")
    except sqlite3.DatabaseError as e:
        problems.append(f"Índice de texto (FTS5) inconsistente: {e}")
    return problems


def rebuild_fts(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO segments_fts(segments_fts) VALUES ('rebuild')")


def backup(conn: sqlite3.Connection, backups_dir: Path, keep: int = 5) -> Path:
    backups_dir.mkdir(parents=True, exist_ok=True)
    target = backups_dir / f"knowledge_hub_{datetime.now().strftime('%Y%m%d_%H%M%S')}.sqlite3"
    n = 1
    while target.exists():
        target = backups_dir / f"knowledge_hub_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{n}.sqlite3"
        n += 1
    dst = sqlite3.connect(str(target))
    try:
        conn.backup(dst)
    finally:
        dst.close()
    olds = sorted(backups_dir.glob("knowledge_hub_*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in olds[keep:]:
        try:
            old.unlink()
        except OSError:
            pass
    return target


def wait_unlocked(conn: sqlite3.Connection, seconds: float = 5.0) -> None:
    end = time.time() + seconds
    while time.time() < end:
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("ROLLBACK")
            return
        except sqlite3.OperationalError:
            time.sleep(0.1)
