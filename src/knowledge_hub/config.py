"""Configuração local da aplicação.

Todos os ficheiros de configuração, a base de dados, os registos e as cópias de
segurança ficam numa pasta local do utilizador. Nada é enviado para fora do
computador.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from importlib import resources
from pathlib import Path
from typing import Any

APP_NAME = "Knowledge Hub"
APP_ID = "KnowledgeHub"

DEFAULT_GENERIC_AUTHORS = [
    "utilizador", "user", "autor", "author", "unknown", "desconhecido",
    "administrador", "administrator", "admin", "windows user",
    "utilizador do windows", "microsoft office user",
    "utilizador do microsoft office", "office", "owner", "proprietario",
    "anacom", "python-docx", "openpyxl", "python-pptx", "libreoffice",
    "pc", "guest", "convidado", "unknown author", "autor desconhecido",
]


def default_home() -> Path:
    env = os.environ.get("KNOWLEDGE_HUB_HOME")
    if env:
        return Path(env)
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / APP_ID
    xdg = os.environ.get("XDG_DATA_HOME")
    return Path(xdg) / "knowledge_hub" if xdg else Path.home() / ".local" / "share" / "knowledge_hub"


@dataclass
class Settings:
    follow_links: bool = False
    skip_hidden: bool = True
    max_file_mb: int = 300
    workers: int = 0  # 0 = automático
    ocr_enabled: bool = True
    ocr_languages: str = "por+eng"
    tessdata_dir: str = ""
    libreoffice_path: str = ""
    use_office_com: bool = True
    legacy_conversion: bool = True
    index_email_attachments: bool = True
    max_cells_per_workbook: int = 300_000
    backup_before_indexing: bool = True
    backups_to_keep: int = 5
    block_network: bool = True
    allow_middle_names: bool = True
    generic_author_names: list[str] = field(default_factory=lambda: list(DEFAULT_GENERIC_AUTHORS))
    font_point_size: int = 11

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Settings":
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})


def _resource_text(name: str) -> str:
    return resources.files("knowledge_hub.resources").joinpath(name).read_text("utf-8")


def default_authors() -> list[dict]:
    return json.loads(_resource_text("authors_default.json"))["authors"]


def base_taxonomy() -> dict:
    return json.loads(_resource_text("taxonomy.json"))


class Config:
    """Acesso aos ficheiros de configuração na pasta local da aplicação."""

    def __init__(self, home: str | Path | None = None):
        self.home = Path(home) if home else default_home()
        for sub in ("", "logs", "backups", "tmp"):
            (self.home / sub).mkdir(parents=True, exist_ok=True)
        self.settings = self.load_settings()

    # caminhos -------------------------------------------------------------
    @property
    def db_path(self) -> Path:
        return self.home / "knowledge_hub.sqlite3"

    @property
    def settings_path(self) -> Path:
        return self.home / "definicoes.json"

    @property
    def authors_path(self) -> Path:
        return self.home / "autores.json"

    @property
    def taxonomy_custom_path(self) -> Path:
        return self.home / "taxonomia_personalizada.json"

    @property
    def logs_dir(self) -> Path:
        return self.home / "logs"

    @property
    def backups_dir(self) -> Path:
        return self.home / "backups"

    @property
    def tmp_dir(self) -> Path:
        return self.home / "tmp"

    # definições -----------------------------------------------------------
    def load_settings(self) -> Settings:
        if self.settings_path.exists():
            try:
                return Settings.from_dict(json.loads(self.settings_path.read_text("utf-8")))
            except (OSError, ValueError, TypeError):
                pass
        return Settings()

    def save_settings(self, settings: Settings | None = None) -> None:
        if settings is not None:
            self.settings = settings
        _atomic_write_json(self.settings_path, asdict(self.settings))

    # autores --------------------------------------------------------------
    def load_authors(self) -> list[dict]:
        if self.authors_path.exists():
            try:
                return json.loads(self.authors_path.read_text("utf-8"))["authors"]
            except (OSError, ValueError, KeyError):
                pass
        return default_authors()

    def save_authors(self, authors: list[dict]) -> None:
        _atomic_write_json(self.authors_path, {"authors": authors})

    # taxonomia ------------------------------------------------------------
    def load_custom_taxonomy(self) -> dict:
        if self.taxonomy_custom_path.exists():
            try:
                return json.loads(self.taxonomy_custom_path.read_text("utf-8"))
            except (OSError, ValueError):
                pass
        return {"themes": [], "add_terms": {}, "classification_terms": []}

    def save_custom_taxonomy(self, data: dict) -> None:
        _atomic_write_json(self.taxonomy_custom_path, data)

    def load_taxonomy(self) -> dict:
        return merge_taxonomy(base_taxonomy(), self.load_custom_taxonomy())


def merge_taxonomy(base: dict, custom: dict) -> dict:
    themes = [dict(t, concepts=[list(c) for c in t.get("concepts", [])]) for t in base.get("themes", [])]
    by_id = {t["id"]: t for t in themes}
    for t in custom.get("themes", []):
        if t.get("id") in by_id:
            continue
        nt = dict(t, concepts=[list(c) for c in t.get("concepts", [])])
        themes.append(nt)
        by_id[nt["id"]] = nt
    for theme_id, concepts in custom.get("add_terms", {}).items():
        if theme_id in by_id:
            by_id[theme_id]["concepts"].extend([list(c) for c in concepts])
    return {
        "themes": themes,
        "classification_terms": list(base.get("classification_terms", [])) + list(custom.get("classification_terms", [])),
    }


def _atomic_write_json(path: Path, data: Any) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, path)
