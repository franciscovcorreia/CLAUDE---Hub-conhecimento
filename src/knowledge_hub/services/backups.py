"""Cópias de segurança e reposição guiada (base de dados local e configurações).

Uma cópia é composta pela base de dados (`knowledge_hub_AAAAMMDD_HHMMSS.sqlite3`, criada com a API de cópia do
SQLite, consistente mesmo com a aplicação aberta) e por um arquivo das configurações com o mesmo nome e a
extensão `.config.zip` (autores, padrões, taxonomia e definições). As cópias ficam na pasta «backups» da área
de dados da aplicação, no mesmo computador. Nada é enviado para fora.

A reposição:
  1. verifica a integridade da cópia escolhida (abertura só de leitura, integrity_check, índice de texto);
  2. guarda o estado atual numa cópia de segurança «antes_da_reposicao» (mesmo que a base atual esteja
     danificada, os ficheiros são copiados tal como estão);
  3. substitui a base de dados (e, se pedido, as configurações) com escrita atómica;
  4. obriga a reabrir a aplicação, para que nenhum componente continue a usar a base anterior.
Os documentos originais nunca são alterados.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from ..storage import db

CONFIG_FILES = ("definicoes.json",)


@dataclass
class BackupInfo:
    path: Path
    created: str
    size: int
    ok: bool
    problems: list[str] = field(default_factory=list)
    documents: int = 0
    files: int = 0
    schema_version: str = ""
    has_config: bool = False
    kind: str = "automática ou manual"

    @property
    def config_path(self) -> Path:
        return self.path.with_suffix(".config.zip")


def _config_members(config) -> list[tuple[Path, str]]:
    out = [(config.home / n, n) for n in CONFIG_FILES if (config.home / n).exists()]
    if config.config_dir.exists():
        out += [(p, f"config/{p.name}") for p in sorted(config.config_dir.glob("*.yaml"))]
    return out


def save_config_archive(config, target: Path) -> Path:
    tmp = target.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for src, arc in _config_members(config):
            z.write(src, arc)
    os.replace(tmp, target)
    return target


def create(config, conn: sqlite3.Connection, keep: int | None = None, label: str = "") -> Path:
    """Cópia de segurança da base de dados e das configurações."""
    keep = keep if keep is not None else config.settings.backups_to_keep
    p = db.backup(conn, config.backups_dir, keep=10_000)
    if label:
        named = p.with_name(p.name.replace("knowledge_hub_", f"knowledge_hub_{label}_", 1))
        os.replace(p, named)
        p = named
    save_config_archive(config, p.with_suffix(".config.zip"))
    _prune(config.backups_dir, keep)
    return p


def _prune(backups_dir: Path, keep: int) -> None:
    """Mantém as «keep» cópias mais recentes (as cópias anteriores a uma reposição não são eliminadas)."""
    olds = sorted((p for p in backups_dir.glob("knowledge_hub_*.sqlite3") if "_antes_da_reposicao_" not in p.name),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    for old in olds[keep:]:
        for f in (old, old.with_suffix(".config.zip")):
            try:
                f.unlink()
            except OSError:
                pass


def verify(path: Path) -> BackupInfo:
    st = path.stat()
    info = BackupInfo(path=path, created=datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                      size=st.st_size, ok=False, has_config=path.with_suffix(".config.zip").exists(),
                      kind="anterior a uma reposição" if "_antes_da_reposicao_" in path.name else "automática ou manual")
    try:
        c = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
        try:
            res = [r[0] for r in c.execute("PRAGMA integrity_check").fetchall()]
            if res != ["ok"]:
                info.problems += res[:5]
            info.documents = c.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            info.files = c.execute("SELECT COUNT(*) FROM files").fetchone()[0]
            row = c.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
            info.schema_version = row[0] if row else ""
            c.execute("SELECT COUNT(*) FROM segments_fts").fetchone()
        finally:
            c.close()
    except sqlite3.DatabaseError as e:
        info.problems.append(f"Não é uma base de dados válida: {e}")
    if info.schema_version and int(info.schema_version) > db.SCHEMA_VERSION:
        info.problems.append("Cópia criada por uma versão mais recente da aplicação.")
    if info.has_config:
        try:
            with zipfile.ZipFile(path.with_suffix(".config.zip")) as z:
                bad = z.testzip()
                if bad:
                    info.problems.append(f"Arquivo de configurações danificado ({bad}).")
        except zipfile.BadZipFile:
            info.problems.append("Arquivo de configurações danificado.")
    info.ok = not info.problems
    return info


def list_backups(config) -> list[BackupInfo]:
    if not config.backups_dir.exists():
        return []
    paths = sorted(config.backups_dir.glob("knowledge_hub_*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [verify(p) for p in paths]


def latest_valid(config) -> BackupInfo | None:
    return next((b for b in list_backups(config) if b.ok), None)


def database_problems(db_path: Path) -> list[str]:
    """Problemas da base de dados atual, sem a alterar (para o arranque)."""
    if not Path(db_path).exists():
        return []
    try:
        c = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
        try:
            res = [r[0] for r in c.execute("PRAGMA quick_check").fetchall()]
            return [] if res == ["ok"] else res[:5]
        finally:
            c.close()
    except sqlite3.DatabaseError as e:
        return [str(e)]


@dataclass
class RestoreReport:
    restored: Path
    safety_copy: Path | None
    config_restored: bool
    documents: int


def restore(config, backup: Path, restore_config: bool = True, close=None) -> RestoreReport:
    """Repõe uma cópia de segurança. «close» é chamado antes da substituição para fechar ligações abertas."""
    info = verify(Path(backup))
    if not info.ok:
        raise ValueError("A cópia escolhida não passou a verificação: " + "; ".join(info.problems))
    config.backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safety = None
    if config.db_path.exists():
        # estado atual guardado tal como está (mesmo que danificado), com o registo WAL
        safety = config.backups_dir / f"knowledge_hub_antes_da_reposicao_{stamp}.sqlite3"
        try:
            src = sqlite3.connect(f"file:{config.db_path.as_posix()}?mode=ro", uri=True)
            dst = sqlite3.connect(str(safety))
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
        except sqlite3.DatabaseError:
            if safety.exists():
                safety.unlink()
            shutil.copy2(config.db_path, safety)
            for suf in ("-wal", "-shm"):
                w = Path(str(config.db_path) + suf)
                if w.exists():
                    shutil.copy2(w, Path(str(safety) + suf))
        save_config_archive(config, safety.with_suffix(".config.zip"))
    if close is not None:
        close()
    tmp = config.db_path.with_suffix(".reposicao.tmp")
    shutil.copy2(info.path, tmp)
    for suf in ("-wal", "-shm"):
        w = Path(str(config.db_path) + suf)
        if w.exists():
            w.unlink()
    os.replace(tmp, config.db_path)
    cfg_done = False
    if restore_config and info.has_config:
        with zipfile.ZipFile(info.config_path) as z:
            names = set(z.namelist())
            # ficheiros que não existiam na altura da cópia (valores por defeito): removidos; a versão atual
            # ficou guardada no arquivo «antes da reposição»
            for src, arc in _config_members(config):
                if arc not in names:
                    src.unlink()
            for name in z.namelist():
                if name not in CONFIG_FILES and not (name.startswith("config/") and name.endswith(".yaml")
                                                     and "/" not in name[7:] and ".." not in name):
                    continue  # só os ficheiros esperados, sem caminhos fora da área da aplicação
                target = config.home / name
                target.parent.mkdir(parents=True, exist_ok=True)
                part = target.with_suffix(target.suffix + ".tmp")
                part.write_bytes(z.read(name))
                os.replace(part, target)
        cfg_done = True
    return RestoreReport(restored=info.path, safety_copy=safety, config_restored=cfg_done, documents=info.documents)


def describe(info: BackupInfo) -> str:
    state = "válida" if info.ok else "com problemas: " + "; ".join(info.problems)
    return (f"{info.created.replace('T', ' ')} · {info.documents} documento(s) · {info.size / 1e6:.1f} MB · "
            f"{'com' if info.has_config else 'sem'} configurações · {info.kind} · {state}")


__all__ = ["BackupInfo", "create", "verify", "list_backups", "latest_valid", "restore", "database_problems",
           "describe", "RestoreReport"]
