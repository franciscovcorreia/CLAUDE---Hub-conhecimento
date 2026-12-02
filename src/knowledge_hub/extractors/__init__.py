"""Registo de extratores por extensão de ficheiro."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..core.models import ExtractedDocument


@dataclass
class ExtractContext:
    """Parâmetros de extração (serializável para processos de trabalho)."""
    ocr_enabled: bool = True
    ocr_languages: str = "por+eng"
    tessdata_dir: str = ""
    libreoffice_path: str = ""
    use_office_com: bool = True
    legacy_conversion: bool = True
    max_cells_per_workbook: int = 300_000
    block_network: bool = True
    tmp_dir: str = ""   # pasta temporária da aplicação (ver knowledge_hub.tempfiles)

    @classmethod
    def from_settings(cls, s, tmp_dir: str = "") -> "ExtractContext":
        return cls(tmp_dir=str(tmp_dir or ""), ocr_enabled=s.ocr_enabled, ocr_languages=s.ocr_languages, tessdata_dir=s.tessdata_dir,
                   libreoffice_path=s.libreoffice_path, use_office_com=s.use_office_com,
                   legacy_conversion=s.legacy_conversion, max_cells_per_workbook=s.max_cells_per_workbook,
                   block_network=s.block_network)


def _lazy(module: str, func: str = "extract") -> Callable[[str, ExtractContext | None], ExtractedDocument]:
    def run(path, ctx=None):
        import importlib
        mod = importlib.import_module(f"{__name__}.{module}")
        return getattr(mod, func)(path, ctx)
    return run


EXTRACTORS: dict[str, Callable] = {
    ".docx": _lazy("docx"), ".docm": _lazy("docx"),
    ".doc": _lazy("legacy", "extract_doc"),
    ".pdf": _lazy("pdf"),
    ".xlsx": _lazy("xlsx"), ".xlsm": _lazy("xlsx"),
    ".xls": _lazy("xlsx", "extract_xls"),
    ".pptx": _lazy("pptx"), ".pptm": _lazy("pptx"),
    ".ppt": _lazy("legacy", "extract_ppt"),
    ".eml": _lazy("email_eml"),
    ".msg": _lazy("email_msg"),
    ".pst": _lazy("pst"), ".ost": _lazy("pst"),
    ".txt": _lazy("textlike", "extract_txt"), ".md": _lazy("textlike", "extract_txt"),
    ".csv": _lazy("textlike", "extract_csv"),
    ".html": _lazy("textlike", "extract_html"), ".htm": _lazy("textlike", "extract_html"),
    ".rtf": _lazy("textlike", "extract_rtf"),
    ".odt": _lazy("textlike", "extract_odf"), ".ods": _lazy("textlike", "extract_odf"),
    ".odp": _lazy("textlike", "extract_odf"),
}

FAMILY: dict[str, str] = {
    ".docx": "word", ".docm": "word", ".doc": "word", ".pdf": "pdf",
    ".xlsx": "excel", ".xlsm": "excel", ".xls": "excel",
    ".pptx": "powerpoint", ".pptm": "powerpoint", ".ppt": "powerpoint",
    ".eml": "email", ".msg": "email", ".pst": "outlook", ".ost": "outlook",
    ".txt": "texto", ".md": "texto", ".csv": "texto", ".html": "html", ".htm": "html",
    ".rtf": "rtf", ".odt": "opendocument", ".ods": "opendocument", ".odp": "opendocument",
}

SUPPORTED_EXTENSIONS = frozenset(EXTRACTORS)


def extract_file(path: str, ext: str, ctx: ExtractContext | None = None) -> ExtractedDocument:
    fn = EXTRACTORS.get(ext.lower())
    if fn is None:
        from ..core.models import ExtractionError
        raise ExtractionError(f"Formato não suportado: {ext}")
    return fn(path, ctx)
