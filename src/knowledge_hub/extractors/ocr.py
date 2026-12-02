"""Localização do Tesseract OCR instalado localmente (nunca se usa OCR externo)."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def tessdata_dir(ctx=None) -> str | None:
    candidates: list[str] = []
    if ctx is not None and getattr(ctx, "tessdata_dir", ""):
        candidates.append(ctx.tessdata_dir)
    if os.environ.get("TESSDATA_PREFIX"):
        candidates.append(os.environ["TESSDATA_PREFIX"])
    if sys.platform == "win32":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                     os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
            candidates.append(os.path.join(base, "Tesseract-OCR", "tessdata"))
    else:
        candidates += ["/usr/share/tesseract-ocr/5/tessdata", "/usr/share/tesseract-ocr/4.00/tessdata",
                       "/usr/share/tessdata", "/usr/local/share/tessdata"]
    for c in candidates:
        p = Path(c)
        if p.is_dir() and any(p.glob("*.traineddata")):
            return str(p)
    return None


def status(ctx=None) -> str:
    td = tessdata_dir(ctx)
    exe = shutil.which("tesseract")
    if td is None:
        return "OCR indisponível: não foi encontrada a pasta tessdata do Tesseract OCR."
    langs = sorted(p.stem for p in Path(td).glob("*.traineddata"))
    msg = f"OCR local disponível (tessdata: {td}; línguas: {', '.join(langs)})"
    if "por" not in langs:
        msg += ". Aviso: falta o idioma português (por.traineddata)."
    if exe is None and sys.platform != "win32":
        msg += " Executável tesseract não encontrado no PATH."
    return msg
