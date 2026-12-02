"""Ficheiros temporários controlados pela aplicação.

Todas as cópias intermédias (conversão de formatos antigos, anexos de correio, perfil do LibreOffice) são
criadas na pasta «tmp» da área de dados da aplicação, com permissões restritas ao utilizador, e não na pasta
temporária geral do sistema. As pastas são eliminadas no fim de cada operação; restos de execuções
interrompidas são eliminados no arranque seguinte.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

PREFIX = "kh_"


def prepare(tmp_dir: str | Path, older_than_s: float = 600) -> Path:
    """Cria a pasta temporária da aplicação (só acessível ao utilizador) e elimina restos antigos."""
    p = Path(tmp_dir)
    p.mkdir(parents=True, exist_ok=True)
    if sys.platform != "win32":
        os.chmod(p, 0o700)
    now = time.time()
    for child in p.iterdir():
        try:
            if child.name.startswith(PREFIX) and now - child.stat().st_mtime >= older_than_s:
                if child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)
                else:
                    child.unlink()
        except OSError:
            pass
    return p


def use_for_process(tmp_dir: str | Path) -> None:
    """Faz com que este processo e os processos que lança (LibreOffice, Tesseract, processos de indexação)
    usem a pasta temporária da aplicação."""
    p = str(prepare(tmp_dir, older_than_s=600))
    tempfile.tempdir = p
    for k in ("TMP", "TEMP", "TMPDIR"):
        os.environ[k] = p


def make_dir(prefix: str, base: str | Path | None = None) -> str:
    """Pasta temporária privada (0700) dentro de «base» (pasta da aplicação), ou da pasta definida para o
    processo quando «base» não é indicada."""
    if base:
        Path(base).mkdir(parents=True, exist_ok=True)
    return tempfile.mkdtemp(prefix=PREFIX + prefix, dir=str(base) if base else None)


def leftovers(tmp_dir: str | Path) -> list[str]:
    p = Path(tmp_dir)
    return sorted(c.name for c in p.iterdir() if c.name.startswith(PREFIX)) if p.exists() else []
