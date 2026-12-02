"""Abertura de documentos e pastas no computador (programas locais associados)."""
from __future__ import annotations

import os
import subprocess
import sys


def open_path(path: str) -> None:
    if not os.path.exists(path):
        raise FileNotFoundError(f"O ficheiro já não existe neste caminho:\n{path}")
    if sys.platform == "win32":
        os.startfile(path)  # noqa: S606 - abre com o programa associado
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def reveal_in_folder(path: str) -> None:
    if not os.path.exists(path):
        raise FileNotFoundError(f"O ficheiro já não existe neste caminho:\n{path}")
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
