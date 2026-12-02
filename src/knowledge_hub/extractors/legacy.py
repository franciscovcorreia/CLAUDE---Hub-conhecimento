"""Formatos binários antigos do Office (DOC, PPT) e conversão local.

Estratégia (por ordem):
1. Conversão local com o LibreOffice (soffice --headless), se instalado.
2. Conversão local com o Microsoft Office instalado (automação COM, só Windows,
   requer pywin32).
3. Recurso: leitura direta do formato binário Word 97-2003 (texto principal)
   e dos metadados OLE. Neste caso os comentários e as alterações não são
   extraídos e o documento fica marcado como "parcial".

Nenhum destes métodos envia dados para fora do computador.
"""
from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

from ..core.models import ExtractedDocument, ExtractionError, Segment
from ..core.text import clean_text


def ole_metadata(path: str) -> dict:
    import olefile

    out: dict[str, str] = {}
    try:
        with olefile.OleFileIO(path) as ole:
            m = ole.get_metadata()
    except Exception:  # noqa: BLE001
        return out

    def dec(v):
        if isinstance(v, bytes):
            for enc in ("utf-8", "cp1252"):
                try:
                    return v.decode(enc).strip("\x00 ").strip()
                except UnicodeDecodeError:
                    continue
        return (v or "").strip() if isinstance(v, str) else ""

    out["title"] = dec(m.title)
    out["author"] = dec(m.author)
    out["last_saved_by"] = dec(m.last_saved_by)
    out["subject"] = dec(m.subject)
    out["company"] = dec(m.company)
    out["keywords"] = dec(m.keywords)
    for key, val in (("created", m.create_time), ("modified", m.last_saved_time)):
        if val and getattr(val, "year", 0) >= 1980:
            out[key] = val.isoformat(timespec="seconds")
    return out


def find_soffice(ctx=None) -> str | None:
    cands = []
    if ctx is not None and getattr(ctx, "libreoffice_path", ""):
        cands.append(ctx.libreoffice_path)
    for name in ("soffice", "libreoffice"):
        w = shutil.which(name)
        if w:
            cands.append(w)
    if sys.platform == "win32":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            cands.append(os.path.join(base, "LibreOffice", "program", "soffice.exe"))
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


@contextmanager
def converted(path: str, target_ext: str, ctx=None):
    """Converte localmente para formato OOXML. Devolve (caminho, método) ou (None, motivo)."""
    from ..tempfiles import make_dir
    tmp = make_dir("conv_", getattr(ctx, "tmp_dir", "") if ctx is not None else "")
    try:
        result = (None, "sem conversor local disponível (LibreOffice ou Microsoft Office)")
        if ctx is None or getattr(ctx, "legacy_conversion", True):
            soffice = find_soffice(ctx)
            if soffice:
                out = _convert_soffice(soffice, path, target_ext, tmp,
                                       block_network=getattr(ctx, "block_network", True) if ctx else True)
                if out:
                    result = (out, "LibreOffice (local)")
            if result[0] is None and sys.platform == "win32" and (ctx is None or getattr(ctx, "use_office_com", True)):
                out = _convert_office_com(path, target_ext, tmp)
                if out:
                    result = (out, "Microsoft Office (local)")
        yield result
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _convert_soffice(soffice: str, path: str, ext: str, outdir: str, block_network: bool = True) -> str | None:
    profile = Path(outdir, "perfil").as_uri()
    cmd = [soffice, "--headless", "--norestore", "--nolockcheck", "--nodefault", "--nofirststartwizard",
           f"-env:UserInstallation={profile}", "--convert-to", ext, "--outdir", outdir, path]
    try:
        env = dict(os.environ)
        if block_network:
            # o LibreOffice não precisa de rede; um proxy inexistente impede qualquer acesso HTTP
            for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY"):
                env[k] = "http://127.0.0.1:9"
            env["NO_PROXY"] = env["no_proxy"] = ""
        for k in ("TMP", "TEMP", "TMPDIR"):  # temporários do LibreOffice dentro da pasta da conversão
            env[k] = outdir
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240, check=False,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = Path(outdir, Path(path).stem + "." + ext)
    return str(out) if out.exists() and out.stat().st_size > 0 else None


def _convert_office_com(path: str, ext: str, outdir: str) -> str | None:  # pragma: no cover - só Windows
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return None
    out = str(Path(outdir, Path(path).stem + "." + ext))
    src = str(Path(path).resolve())
    pythoncom.CoInitialize()
    try:
        if ext == "docx":
            app = win32com.client.DispatchEx("Word.Application")
            app.Visible = False
            app.DisplayAlerts = 0
            try:
                doc = app.Documents.Open(src, ConfirmConversions=False, ReadOnly=True, AddToRecentFiles=False)
                doc.SaveAs2(out, FileFormat=16)
                doc.Close(False)
            finally:
                app.Quit()
        elif ext == "pptx":
            app = win32com.client.DispatchEx("PowerPoint.Application")
            try:
                pres = app.Presentations.Open(src, ReadOnly=True, Untitled=False, WithWindow=False)
                pres.SaveAs(out, 24)
                pres.Close()
            finally:
                app.Quit()
        elif ext == "xlsx":
            app = win32com.client.DispatchEx("Excel.Application")
            app.Visible = False
            app.DisplayAlerts = False
            try:
                wb = app.Workbooks.Open(src, ReadOnly=True, AddToMru=False)
                wb.SaveAs(out, FileFormat=51)
                wb.Close(False)
            finally:
                app.Quit()
    except Exception:  # noqa: BLE001
        return None
    finally:
        pythoncom.CoUninitialize()
    return out if os.path.exists(out) else None


def word97_text(path: str) -> str:
    """Texto principal de um .doc (Word 97-2003) através da tabela de peças (piece table)."""
    import olefile

    with olefile.OleFileIO(path) as ole:
        if not ole.exists("WordDocument"):
            raise ExtractionError("O ficheiro .doc não contém o fluxo WordDocument.")
        wd = ole.openstream("WordDocument").read()
        flags = struct.unpack_from("<H", wd, 0x0A)[0]
        if flags & 0x0100:
            raise ExtractionError("Documento Word cifrado (protegido por palavra-passe).")
        table_name = "1Table" if flags & 0x0200 else "0Table"
        if not ole.exists(table_name):
            raise ExtractionError("Estrutura interna do .doc incompleta.")
        table = ole.openstream(table_name).read()
    ccp_text = struct.unpack_from("<I", wd, 0x4C)[0]
    fc_clx, lcb_clx = struct.unpack_from("<II", wd, 0x1A2)
    clx = table[fc_clx:fc_clx + lcb_clx]
    i = 0
    while i < len(clx) and clx[i] == 0x01:
        cb = struct.unpack_from("<H", clx, i + 1)[0]
        i += 3 + cb
    if i >= len(clx) or clx[i] != 0x02:
        raise ExtractionError("Tabela de peças do .doc não encontrada.")
    lcb = struct.unpack_from("<I", clx, i + 1)[0]
    plc = clx[i + 5:i + 5 + lcb]
    n = (lcb - 4) // 12
    cps = struct.unpack_from(f"<{n + 1}I", plc, 0)
    out = []
    remaining = ccp_text
    for k in range(n):
        if remaining <= 0:
            break
        pcd = plc[4 * (n + 1) + 8 * k: 4 * (n + 1) + 8 * (k + 1)]
        fc = struct.unpack_from("<I", pcd, 2)[0]
        length = min(cps[k + 1] - cps[k], remaining)
        if fc & 0x40000000:
            start = (fc & ~0x40000000) // 2
            out.append(wd[start:start + length].decode("cp1252", "replace"))
        else:
            out.append(wd[fc:fc + 2 * length].decode("utf-16-le", "replace"))
        remaining -= length
    text = "".join(out)
    # remover códigos de campo: \x13 instrução \x14 resultado \x15
    res = []
    depth = 0
    for ch in text:
        if ch == "\x13":
            depth += 1
            continue
        if ch == "\x14":
            depth = max(0, depth - 1)
            continue
        if ch == "\x15":
            continue
        if depth == 0:
            res.append(ch)
    text = "".join(res).replace("\x07", "\t").replace("\x0b", "\n").replace("\r", "\n").replace("\x0c", "\n")
    return text


def extract_doc(path: str, ctx=None) -> ExtractedDocument:
    from . import docx

    with converted(path, "docx", ctx) as (out, method):
        if out:
            d = docx.extract(out, ctx)
            d.extractor = "doc→docx"
            d.notes.append(f"Convertido localmente de .doc para .docx com {method}.")
            return d
        reason = method
    meta = ole_metadata(path)
    text = word97_text(path)
    segs = [Segment(kind="corpo", text=t, location=f"Parágrafo {i}")
            for i, t in enumerate((clean_text(p) for p in text.split("\n")), start=1) if len(t) >= 2]
    return ExtractedDocument(
        title=meta.get("title", ""), author=meta.get("author", ""), last_modified_by=meta.get("last_saved_by", ""),
        company=meta.get("company", ""), subject=meta.get("subject", ""), created=meta.get("created", ""),
        modified=meta.get("modified", ""), segments=segs, partial=True, extractor="word97-bin",
        notes=[f"Leitura parcial do .doc ({reason}): apenas o texto principal; comentários e controlo de "
               "alterações requerem o LibreOffice ou o Microsoft Office instalados."])


def extract_ppt(path: str, ctx=None) -> ExtractedDocument:
    from . import pptx

    with converted(path, "pptx", ctx) as (out, method):
        if out:
            d = pptx.extract(out, ctx)
            d.extractor = "ppt→pptx"
            d.notes.append(f"Convertido localmente de .ppt para .pptx com {method}.")
            return d
        reason = method
    meta = ole_metadata(path)
    return ExtractedDocument(
        title=meta.get("title", ""), author=meta.get("author", ""), last_modified_by=meta.get("last_saved_by", ""),
        created=meta.get("created", ""), modified=meta.get("modified", ""), partial=True, extractor="ole-meta",
        notes=[f"Apresentação .ppt não lida ({reason}). Só foram registados os metadados. "
               "Instale o LibreOffice ou use o Microsoft PowerPoint para converter."])
