"""Gestão da biblioteca: várias pastas independentes, exclusões e limpeza."""
from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass

from ..storage.db import now_iso, path_key, transaction


@dataclass
class FolderInfo:
    id: int
    path: str
    enabled: bool
    added_at: str
    last_scan_at: str | None
    last_status: str | None
    file_count: int
    indexed_count: int
    error_count: int
    pending_count: int
    exclusions: list[str]
    formats: dict[str, int] = None
    subfolders: int = 0
    priority_count: int = 0

    @property
    def formats_text(self) -> str:
        return ", ".join(f"{k.lstrip('.').upper()} {v}" for k, v in sorted((self.formats or {}).items(),
                                                                         key=lambda kv: -kv[1]))


def _is_within(child_key: str, parent_key: str) -> bool:
    if child_key == parent_key:
        return True
    parent = parent_key.rstrip("\\/") + os.sep
    return child_key.startswith(parent)


class Library:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def add_folder(self, path: str) -> tuple[int, list[str]]:
        """Acrescenta uma pasta. Devolve (id, avisos de sobreposição)."""
        if not path or not os.path.isdir(path):
            raise ValueError(f"A pasta não existe ou não está acessível: {path}")
        full = os.path.normpath(os.path.abspath(path))
        key = path_key(full)
        row = self.conn.execute("SELECT id FROM folders WHERE path_key=?", (key,)).fetchone()
        if row:
            raise ValueError("Esta pasta já faz parte da biblioteca.")
        warnings = []
        for r in self.conn.execute("SELECT path, path_key FROM folders"):
            if _is_within(key, r["path_key"]):
                warnings.append(f"Está contida na pasta já registada «{r['path']}». "
                                "Os ficheiros comuns serão processados uma única vez.")
            elif _is_within(r["path_key"], key):
                warnings.append(f"Contém a pasta já registada «{r['path']}». "
                                "Os ficheiros comuns serão processados uma única vez.")
        cur = self.conn.execute("INSERT INTO folders(path, path_key, added_at) VALUES (?,?,?)", (full, key, now_iso()))
        return cur.lastrowid, warnings

    def add_file(self, path: str) -> int:
        """Acrescenta um ficheiro avulso (por exemplo, um documento analisado que o utilizador decidiu indexar)."""
        if not path or not os.path.isfile(path):
            raise ValueError(f"O ficheiro não existe ou não está acessível: {path}")
        full = os.path.normpath(os.path.abspath(path))
        key = path_key(full)
        row = self.conn.execute("SELECT id FROM folders WHERE path_key=?", (key,)).fetchone()
        if row:
            return row["id"]
        return self.conn.execute("INSERT INTO folders(path, path_key, added_at) VALUES (?,?,?)",
                                 (full, key, now_iso())).lastrowid

    def remove_folder(self, folder_id: int) -> None:
        with transaction(self.conn):
            self.conn.execute("DELETE FROM folders WHERE id=?", (folder_id,))
            cleanup_orphans(self.conn)

    def set_enabled(self, folder_id: int, enabled: bool) -> None:
        self.conn.execute("UPDATE folders SET enabled=? WHERE id=?", (1 if enabled else 0, folder_id))

    def add_exclusion(self, folder_id: int, path: str) -> None:
        folder = self.conn.execute("SELECT path_key FROM folders WHERE id=?", (folder_id,)).fetchone()
        if folder is None:
            raise ValueError("Pasta inexistente.")
        full = os.path.normpath(os.path.abspath(path))
        key = path_key(full)
        if key == folder["path_key"] or not _is_within(key, folder["path_key"]):
            raise ValueError("A subpasta a excluir tem de estar dentro da pasta selecionada.")
        with transaction(self.conn):
            self.conn.execute("INSERT OR IGNORE INTO folder_exclusions(folder_id, path, path_key) VALUES (?,?,?)",
                              (folder_id, full, key))
            # desligar desde já os ficheiros da subpasta excluída
            ids = [r["id"] for r in self.conn.execute(
                "SELECT f.id, f.path_key FROM files f JOIN file_folders ff ON ff.file_id=f.id WHERE ff.folder_id=?",
                (folder_id,)) if _is_within(r["path_key"], key)]
            self.conn.executemany("DELETE FROM file_folders WHERE file_id=? AND folder_id=?",
                                  [(i, folder_id) for i in ids])
            cleanup_orphans(self.conn)

    def remove_exclusion(self, folder_id: int, path: str) -> None:
        self.conn.execute("DELETE FROM folder_exclusions WHERE folder_id=? AND path_key=?", (folder_id, path_key(path)))

    def exclusions(self, folder_id: int) -> list[str]:
        return [r["path"] for r in self.conn.execute(
            "SELECT path FROM folder_exclusions WHERE folder_id=? ORDER BY path", (folder_id,))]

    def folders(self) -> list[FolderInfo]:
        out = []
        for r in self.conn.execute("SELECT * FROM folders ORDER BY path"):
            counts = {row["status"]: row["n"] for row in self.conn.execute(
                "SELECT f.status, COUNT(*) n FROM files f JOIN file_folders ff ON ff.file_id=f.id "
                "WHERE ff.folder_id=? GROUP BY f.status", (r["id"],))}
            fmts = {row["ext"]: row["n"] for row in self.conn.execute(
                "SELECT f.ext, COUNT(*) n FROM files f JOIN file_folders ff ON ff.file_id=f.id "
                "WHERE ff.folder_id=? GROUP BY f.ext", (r["id"],))}
            dirs = {os.path.dirname(row["path"]) for row in self.conn.execute(
                "SELECT f.path FROM files f JOIN file_folders ff ON ff.file_id=f.id WHERE ff.folder_id=?", (r["id"],))}
            root = os.path.normcase(os.path.normpath(r["path"]))
            subs = set()
            for d in dirs:
                rel = os.path.relpath(os.path.normcase(os.path.normpath(d)), root)
                parts = [] if rel == "." else rel.split(os.sep)
                for i in range(1, len(parts) + 1):
                    subs.add(os.sep.join(parts[:i]))
            prio = self.conn.execute(
                "SELECT COUNT(DISTINCT d.id) FROM documents d JOIN files f ON f.document_id=d.id "
                "JOIN file_folders ff ON ff.file_id=f.id WHERE ff.folder_id=? AND d.is_institutional=1",
                (r["id"],)).fetchone()[0]
            out.append(FolderInfo(
                id=r["id"], path=r["path"], enabled=bool(r["enabled"]), added_at=r["added_at"],
                last_scan_at=r["last_scan_at"], last_status=r["last_status"],
                file_count=sum(counts.values()), indexed_count=counts.get("indexado", 0),
                error_count=counts.get("erro", 0), pending_count=counts.get("pendente", 0),
                exclusions=self.exclusions(r["id"]), formats=fmts, subfolders=len(subs), priority_count=prio))
        return out

    def folder_files(self, folder_id: int) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT f.* FROM files f JOIN file_folders ff ON ff.file_id=f.id WHERE ff.folder_id=? ORDER BY f.path",
            (folder_id,)).fetchall()


def cleanup_orphans(conn: sqlite3.Connection) -> int:
    """Remove ficheiros sem pasta e documentos sem ficheiro (com o respetivo índice)."""
    conn.execute("DELETE FROM files WHERE id NOT IN (SELECT file_id FROM file_folders)")
    cur = conn.execute(
        "DELETE FROM documents WHERE parent_id IS NULL AND id NOT IN "
        "(SELECT document_id FROM files WHERE document_id IS NOT NULL)")
    return cur.rowcount
