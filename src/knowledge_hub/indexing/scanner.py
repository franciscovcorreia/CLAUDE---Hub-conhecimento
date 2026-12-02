"""Leitura recursiva de várias pastas, sem limite de profundidade.

- Ligações simbólicas e junções (junctions) do Windows não são seguidas por
  defeito, para evitar ciclos. Se o utilizador ativar essa opção, os ciclos são
  evitados através da identidade (dispositivo, inode) de cada pasta visitada.
- Erros de acesso (permissões, caminhos longos, pastas desligadas) são
  registados e a leitura continua.
- Pastas sobrepostas: cada ficheiro é identificado pelo caminho normalizado;
  um ficheiro encontrado por duas pastas fica ligado a ambas, mas é
  processado uma única vez.
"""
from __future__ import annotations

import os
import sqlite3
import stat
import sys
import threading
from dataclasses import dataclass, field
from typing import Callable, Iterator

from ..storage.db import now_iso, path_key, transaction
from .library import _is_within, cleanup_orphans

FILE_ATTRIBUTE_HIDDEN = 0x2
FILE_ATTRIBUTE_SYSTEM = 0x4
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
SKIP_NAMES = {"thumbs.db", "desktop.ini", ".ds_store"}


@dataclass
class ScanStats:
    folders: int = 0
    seen: int = 0
    new: int = 0
    changed: int = 0
    unchanged: int = 0
    removed: int = 0
    links_skipped: int = 0
    errors: list[tuple[str, str]] = field(default_factory=list)
    unavailable: list[str] = field(default_factory=list)


def long_path(p: str) -> str:
    """No Windows, prefixo \\\\?\\ para caminhos com mais de 260 caracteres."""
    if sys.platform == "win32" and len(p) >= 248 and not p.startswith("\\\\?\\"):
        p = os.path.abspath(p)
        return "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p
    return p


def display_path(p: str) -> str:
    if p.startswith("\\\\?\\UNC\\"):
        return "\\\\" + p[8:]
    if p.startswith("\\\\?\\"):
        return p[4:]
    return p


def _is_link(entry: os.DirEntry) -> bool:
    try:
        if entry.is_symlink():
            return True
        is_junction = getattr(entry, "is_junction", None)
        if is_junction is not None and is_junction():
            return True
        if sys.platform == "win32":
            st = entry.stat(follow_symlinks=False)
            return bool(getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        return False
    return False


def _is_hidden(entry: os.DirEntry) -> bool:
    if entry.name.startswith("."):
        return True
    if sys.platform == "win32":
        try:
            attrs = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
            return bool(attrs & (FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM))
        except OSError:
            return False
    return False


def walk_files(root: str, *, exclusions: set[str], extensions: frozenset[str], follow_links: bool = False,
               skip_hidden: bool = True, errors: list | None = None, stats: ScanStats | None = None,
               cancel: threading.Event | None = None) -> Iterator[tuple[str, os.stat_result]]:
    errors = errors if errors is not None else []
    stack = [long_path(root)]
    visited: set[tuple[int, int]] = set()
    if follow_links:
        try:
            st = os.stat(stack[0])
            visited.add((st.st_dev, st.st_ino))
        except OSError:
            pass
    while stack:
        if cancel is not None and cancel.is_set():
            return
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                entries = list(it)
        except OSError as e:
            errors.append((display_path(d), _os_error_message(e)))
            continue
        entries.sort(key=lambda e: e.name.lower())
        subdirs = []
        for entry in entries:
            try:
                if _is_link(entry):
                    if not follow_links:
                        if stats is not None:
                            stats.links_skipped += 1
                        continue
                    if entry.is_dir(follow_symlinks=True):
                        st = entry.stat(follow_symlinks=True)
                        ident = (st.st_dev, st.st_ino)
                        if ident in visited:
                            continue
                        visited.add(ident)
                        if path_key(display_path(entry.path)) not in exclusions:
                            subdirs.append(entry.path)
                        continue
                if skip_hidden and _is_hidden(entry):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if path_key(display_path(entry.path)) in exclusions:
                        continue
                    if follow_links:
                        st = entry.stat(follow_symlinks=False)
                        ident = (st.st_dev, st.st_ino)
                        if ident in visited:
                            continue
                        visited.add(ident)
                    subdirs.append(entry.path)
                elif entry.is_file(follow_symlinks=follow_links):
                    name = entry.name
                    low = name.lower()
                    if low.startswith("~$") or low in SKIP_NAMES:
                        continue
                    ext = os.path.splitext(low)[1]
                    if ext not in extensions:
                        continue
                    st = entry.stat(follow_symlinks=follow_links)
                    if not stat.S_ISREG(st.st_mode):
                        continue
                    yield display_path(entry.path), st
            except OSError as e:
                errors.append((display_path(entry.path), _os_error_message(e)))
        stack.extend(reversed(subdirs))


def _os_error_message(e: OSError) -> str:
    if isinstance(e, PermissionError):
        return "Sem permissão de acesso."
    if isinstance(e, FileNotFoundError):
        return "Caminho inexistente (pode ter sido movido ou apagado)."
    return f"Erro de acesso: {e.strerror or e}"


def scan_folders(conn: sqlite3.Connection, folder_ids: list[int] | None, *, extensions: frozenset[str],
                 follow_links: bool = False, skip_hidden: bool = True,
                 progress: Callable[[str, int, int, str], None] | None = None,
                 cancel: threading.Event | None = None, run_id: int | None = None) -> ScanStats:
    stats = ScanStats()
    q = "SELECT * FROM folders WHERE enabled=1"
    params: list = []
    if folder_ids:
        q += f" AND id IN ({','.join('?' * len(folder_ids))})"
        params = list(folder_ids)
    folders = conn.execute(q, params).fetchall()
    # pastas sobrepostas: ficheiros já vistos nesta leitura não são reavaliados
    seen_global: dict[str, int] = {}
    for folder in folders:
        if cancel is not None and cancel.is_set():
            break
        stats.folders += 1
        root = folder["path"]
        if os.path.isfile(long_path(root)):  # ficheiro avulso acrescentado pelo utilizador
            ext = os.path.splitext(root)[1].lower()
            if ext in extensions:
                key = path_key(root)
                fid = seen_global.get(key) or _upsert_file(conn, root, key, os.stat(long_path(root)), stats)
                seen_global[key] = fid
                stats.seen += 1
                conn.execute("INSERT OR IGNORE INTO file_folders(file_id, folder_id) VALUES (?,?)", (fid, folder["id"]))
            conn.execute("UPDATE folders SET last_scan_at=?, last_status='atualizada' WHERE id=?", (now_iso(), folder["id"]))
            continue
        if not os.path.isdir(long_path(root)):
            stats.unavailable.append(root)
            stats.errors.append((root, "Pasta indisponível (desligada, movida ou sem acesso). "
                                       "Os documentos já indexados foram mantidos."))
            conn.execute("UPDATE folders SET last_status='indisponível' WHERE id=?", (folder["id"],))
            continue
        exclusions = {r["path_key"] for r in conn.execute(
            "SELECT path_key FROM folder_exclusions WHERE folder_id=?", (folder["id"],))}
        linked: set[int] = set()
        errors: list[tuple[str, str]] = []
        batch = 0
        conn.execute("BEGIN IMMEDIATE")
        try:
            for path, st in walk_files(root, exclusions=exclusions, extensions=extensions,
                                       follow_links=follow_links, skip_hidden=skip_hidden,
                                       errors=errors, stats=stats, cancel=cancel):
                key = path_key(path)
                if key in seen_global:
                    fid = seen_global[key]
                else:
                    stats.seen += 1
                    fid = _upsert_file(conn, path, key, st, stats)
                    seen_global[key] = fid
                conn.execute("INSERT OR IGNORE INTO file_folders(file_id, folder_id) VALUES (?,?)", (fid, folder["id"]))
                linked.add(fid)
                batch += 1
                if batch % 500 == 0:
                    conn.execute("COMMIT")
                    conn.execute("BEGIN IMMEDIATE")
                    if progress:
                        progress("leitura", stats.seen, 0, path)
            cancelled = cancel is not None and cancel.is_set()
            if not cancelled:
                # ligações desta pasta a ficheiros que já não existem (ou foram excluídos)
                old = [r["file_id"] for r in conn.execute(
                    "SELECT file_id FROM file_folders WHERE folder_id=?", (folder["id"],))]
                gone = [fid for fid in old if fid not in linked]
                # um ficheiro inacessível por erro de leitura de uma subpasta não é removido
                err_dirs = [path_key(p) for p, _ in errors]
                keep = set()
                if err_dirs and gone:
                    for r in conn.execute(f"SELECT id, path_key FROM files WHERE id IN ({','.join('?' * len(gone))})", gone):
                        if any(_is_within(r["path_key"], ed) for ed in err_dirs):
                            keep.add(r["id"])
                gone = [g for g in gone if g not in keep]
                conn.executemany("DELETE FROM file_folders WHERE file_id=? AND folder_id=?",
                                 [(g, folder["id"]) for g in gone])
                stats.removed += len(gone)
                status = "com erros de acesso" if errors else "atualizada"
                conn.execute("UPDATE folders SET last_scan_at=?, last_status=? WHERE id=?",
                             (now_iso(), status, folder["id"]))
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        for p, msg in errors:
            conn.execute("INSERT INTO errors(run_id, path, stage, message, created_at) VALUES (?,?,?,?,?)",
                         (run_id, p, "leitura de pastas", msg, now_iso()))
        stats.errors.extend(errors)
    with transaction(conn):
        cleanup_orphans(conn)
    return stats


def _upsert_file(conn, path: str, key: str, st: os.stat_result, stats: ScanStats) -> int:
    row = conn.execute("SELECT id, size, mtime, status, path FROM files WHERE path_key=?", (key,)).fetchone()
    name = os.path.basename(path)
    ext = os.path.splitext(name)[1].lower()
    ts = now_iso()
    if row is None:
        cur = conn.execute(
            "INSERT INTO files(path, path_key, name, ext, size, mtime, status, first_seen, last_seen) "
            "VALUES (?,?,?,?,?,?, 'pendente', ?, ?)", (path, key, name, ext, st.st_size, st.st_mtime, ts, ts))
        stats.new += 1
        return cur.lastrowid
    changed = row["size"] != st.st_size or abs((row["mtime"] or 0) - st.st_mtime) > 1e-3
    if changed:
        conn.execute("UPDATE files SET size=?, mtime=?, status='pendente', error=NULL, last_seen=?, path=?, name=? "
                     "WHERE id=?", (st.st_size, st.st_mtime, ts, path, name, row["id"]))
        stats.changed += 1
    else:
        conn.execute("UPDATE files SET last_seen=?, path=?, name=? WHERE id=?", (ts, path, name, row["id"]))
        stats.unchanged += 1
    return row["id"]
