"""Configuração local da aplicação.

Todos os ficheiros de configuração, a base de dados, os registos e as cópias de
segurança ficam numa pasta local do utilizador (por defeito
%LOCALAPPDATA%\\KnowledgeHub). Nada é enviado para fora do computador nem
guardado no repositório de código.

Ficheiros editáveis sem alterar o código (pasta config/ dos dados):
  author_allowlist.yaml              autores autorizados
  priority_document_patterns.yaml    padrões de contributos institucionais GIN/DGII-GIN
  taxonomia.yaml                     temas, conceitos e sinónimos
Na primeira utilização são copiados a partir das versões por defeito incluídas
no programa (src/knowledge_hub/resources).
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

APP_NAME = "Knowledge Hub"
APP_ID = "KnowledgeHub"

AUTHORS_FILE = "author_allowlist.yaml"
PATTERNS_FILE = "priority_document_patterns.yaml"
TAXONOMY_FILE = "taxonomia.yaml"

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
    # modo portátil: pasta "dados" junto ao executável (ex.: versão ZIP numa pasta pessoal ou pen cifrada)
    if getattr(sys, "frozen", False):
        portable = Path(sys.executable).resolve().parent / "dados"
        if portable.is_dir():
            return portable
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
    allow_middle_names: bool = False  # D3: só nomes e variantes expressamente configurados
    record_search_history: bool = False  # D4: o texto das pesquisas não é guardado por defeito
    generic_author_names: list[str] = field(default_factory=lambda: list(DEFAULT_GENERIC_AUTHORS))
    font_point_size: int = 11
    settings_version: int = 3

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Settings":
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})


# --- recursos por defeito ----------------------------------------------------

def resource_text(name: str) -> str:
    return resources.files("knowledge_hub.resources").joinpath(name).read_text("utf-8")


def _yaml(text: str) -> Any:
    return yaml.safe_load(text) or {}


def authors_from_yaml(data: dict) -> list[dict]:
    out = []
    for a in data.get("autores", []) or []:
        name = str(a.get("nome", "")).strip()
        if not name:
            continue
        out.append({"id": str(a.get("id") or _slug(name)), "name": name, "kind": a.get("tipo", "pessoa") or "pessoa",
                    "aliases": [str(x) for x in a.get("variantes") or []],
                    "initials": [str(x) for x in a.get("iniciais") or []],
                    "emails": [str(x) for x in a.get("emails") or []]})
    return out


def authors_to_yaml(authors: list[dict]) -> dict:
    return {"autores": [{"id": a["id"], "nome": a["name"], "tipo": a.get("kind", "pessoa"),
                         "variantes": list(a.get("aliases", [])), "iniciais": list(a.get("initials", [])),
                         "emails": list(a.get("emails", []))} for a in authors]}


def taxonomy_from_yaml(data: dict) -> dict:
    themes = []
    for t in data.get("temas", []) or []:
        label = str(t.get("tema", "")).strip()
        if not label:
            continue
        concepts = [[str(x) for x in c if str(x).strip()] for c in t.get("conceitos") or [] if c]
        themes.append({"id": str(t.get("id") or _slug(label)), "label": label, "concepts": [c for c in concepts if c],
                       "definition": str(t.get("definicao") or ""),
                       "related": [str(x) for x in t.get("temas_relacionados") or []],
                       "parent": str(t.get("tema_pai") or "")})
    return {"themes": themes}


def taxonomy_to_yaml(tax: dict) -> dict:
    out = []
    for t in tax["themes"]:
        item = {"id": t["id"], "tema": t["label"], "definicao": t.get("definition", ""),
                "conceitos": t.get("concepts", []), "temas_relacionados": t.get("related", [])}
        if t.get("parent"):
            item["tema_pai"] = t["parent"]
        out.append(item)
    return {"temas": out}


def default_authors() -> list[dict]:
    return authors_from_yaml(_yaml(resource_text(AUTHORS_FILE)))


def base_taxonomy() -> dict:
    return taxonomy_from_yaml(_yaml(resource_text(TAXONOMY_FILE)))


def default_patterns() -> dict:
    return _yaml(resource_text(PATTERNS_FILE))


def _slug(s: str) -> str:
    from .core.text import strip_accents
    return "".join(c if c.isalnum() else "_" for c in strip_accents(s).lower()).strip("_") or "item"


# --- configuração do utilizador ----------------------------------------------

class Config:
    """Acesso aos ficheiros de configuração na pasta local da aplicação."""

    def __init__(self, home: str | Path | None = None):
        self.home = Path(home) if home else default_home()
        for sub in ("", "logs", "backups", "tmp", "config"):
            (self.home / sub).mkdir(parents=True, exist_ok=True)
        self.settings = self.load_settings()
        self._migrate_legacy()
        if self.settings.settings_version < 3:
            self._migrate_nomenclature()

    # caminhos -------------------------------------------------------------
    @property
    def db_path(self) -> Path:
        return self.home / "knowledge_hub.sqlite3"

    @property
    def settings_path(self) -> Path:
        return self.home / "definicoes.json"

    @property
    def config_dir(self) -> Path:
        return self.home / "config"

    @property
    def authors_path(self) -> Path:
        return self.config_dir / AUTHORS_FILE

    @property
    def patterns_path(self) -> Path:
        return self.config_dir / PATTERNS_FILE

    @property
    def taxonomy_path(self) -> Path:
        return self.config_dir / TAXONOMY_FILE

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
                data = json.loads(self.settings_path.read_text("utf-8"))
                if int(data.get("settings_version", 1)) < 2:
                    # Versão 0.3.x: as decisões D3 e D4 mudaram os valores por defeito. Os valores antigos eram
                    # os por defeito (não escolhas do utilizador), por isso passam aos novos valores seguros.
                    data["allow_middle_names"] = False
                    data["record_search_history"] = False
                    data["settings_version"] = 2
                    s = Settings.from_dict(data)
                    _atomic_write(self.settings_path, json.dumps(asdict(s), ensure_ascii=False, indent=2))
                    return s
                return Settings.from_dict(data)
            except (OSError, ValueError, TypeError):
                pass
        return Settings()

    def save_settings(self, settings: Settings | None = None) -> None:
        if settings is not None:
            self.settings = settings
        _atomic_write(self.settings_path, json.dumps(asdict(self.settings), ensure_ascii=False, indent=2))

    # ficheiros YAML editáveis ---------------------------------------------
    def ensure_user_file(self, name: str) -> Path:
        """Copia a versão por defeito para a pasta config/ se ainda não existir."""
        p = self.config_dir / name
        if not p.exists():
            _atomic_write(p, resource_text(name))
        return p

    def _read_user_yaml(self, name: str) -> dict:
        p = self.ensure_user_file(name)
        try:
            return _yaml(p.read_text("utf-8"))
        except (OSError, yaml.YAMLError) as e:
            raise ConfigError(f"O ficheiro {p} tem um erro de formato YAML: {e}") from e

    def _write_user_yaml(self, name: str, data: dict) -> None:
        header = "".join(line + "\n" for line in resource_text(name).splitlines() if line.startswith("#"))
        _atomic_write(self.config_dir / name,
                      header + yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=140))

    def load_authors(self) -> list[dict]:
        return authors_from_yaml(self._read_user_yaml(AUTHORS_FILE))

    def save_authors(self, authors: list[dict]) -> None:
        self._write_user_yaml(AUTHORS_FILE, authors_to_yaml(authors))

    def load_taxonomy(self) -> dict:
        return taxonomy_from_yaml(self._read_user_yaml(TAXONOMY_FILE))

    def save_taxonomy(self, tax: dict) -> None:
        self._write_user_yaml(TAXONOMY_FILE, taxonomy_to_yaml(tax))

    def load_patterns(self) -> dict:
        return self._read_user_yaml(PATTERNS_FILE)

    def save_patterns(self, data: dict) -> None:
        self._write_user_yaml(PATTERNS_FILE, data)

    def add_classification_phrase(self, phrase: str, doc_kind: str) -> None:
        """Acrescenta uma variante aprovada pelo utilizador aos padrões de documentos prioritários."""
        data = self.load_patterns()
        for t in data.get("tipos_documentais", []):
            if t.get("tipo") == doc_kind:
                t.setdefault("frases", [])
                if phrase not in t["frases"]:
                    t["frases"].append(phrase)
                break
        else:
            data.setdefault("tipos_documentais", []).append(
                {"tipo": doc_kind, "designacao": doc_kind, "peso": 2, "frases": [phrase], "regex": []})
        self.save_patterns(data)

    # migração da versão 0.3 (nomenclatura) -----------------------------------
    def _migrate_nomenclature(self) -> None:
        """Versão 0.4.0: as únicas designações institucionais são GIN e DGII-GIN e as consultas públicas
        deixaram de ser categoria. As cópias do utilizador dos ficheiros YAML são atualizadas; as versões
        anteriores ficam guardadas com o sufixo «.anterior-0.3.yaml». As variantes aprovadas pelo utilizador
        para tipos documentais que se mantêm são preservadas."""
        retired_groups = {"GIM", "CIG"}
        retired_kinds = {"resposta_consulta", "consulta_publica"}
        if self.patterns_path.exists():
            try:
                old = _yaml(self.patterns_path.read_text("utf-8"))
            except (OSError, yaml.YAMLError):
                old = {}
            backup = self.patterns_path.with_suffix(".anterior-0.3.yaml")
            if not backup.exists():
                _atomic_write(backup, self.patterns_path.read_text("utf-8"))
            new = default_patterns()
            keep = {g["rotulo"] for g in new.get("grupos", [])}
            for g in old.get("grupos", []) or []:  # grupos acrescentados pelo utilizador (não retirados)
                if g.get("rotulo") not in retired_groups and g.get("rotulo") not in keep:
                    new["grupos"].append(g)
            by_kind = {t["tipo"]: t for t in new.get("tipos_documentais", [])}
            for t in old.get("tipos_documentais", []) or []:
                if t.get("tipo") in retired_kinds or t.get("tipo") not in by_kind:
                    continue
                for ph in t.get("frases") or []:
                    if ph not in by_kind[t["tipo"]]["frases"]:
                        by_kind[t["tipo"]]["frases"].append(ph)
            self.save_patterns(new)
        if self.taxonomy_path.exists():
            try:
                tax = self.load_taxonomy()
            except ConfigError:
                tax = None
            if tax is not None:
                backup = self.taxonomy_path.with_suffix(".anterior-0.3.yaml")
                if not backup.exists():
                    _atomic_write(backup, self.taxonomy_path.read_text("utf-8"))
                tax["themes"] = [t for t in tax["themes"] if t["id"] != "consultas"]
                for t in tax["themes"]:
                    t["related"] = [r for r in t.get("related", []) if r != "consultas"]
                self.save_taxonomy(tax)
        self.settings.settings_version = 3
        self.save_settings()

    # migração da versão 0.1 (JSON) ------------------------------------------
    def _migrate_legacy(self) -> None:
        old_authors = self.home / "autores.json"
        if old_authors.exists() and not self.authors_path.exists():
            try:
                self.save_authors(json.loads(old_authors.read_text("utf-8"))["authors"])
                old_authors.rename(old_authors.with_suffix(".json.migrado"))
            except (OSError, ValueError, KeyError):
                pass
        old_tax = self.home / "taxonomia_personalizada.json"
        if old_tax.exists() and not self.taxonomy_path.exists():
            try:
                custom = json.loads(old_tax.read_text("utf-8"))
                tax = base_taxonomy()
                by_id = {t["id"]: t for t in tax["themes"]}
                for t in custom.get("themes", []):
                    if t.get("id") not in by_id:
                        tax["themes"].append({"id": t["id"], "label": t["label"], "concepts": t.get("concepts", [])})
                for tid, concepts in custom.get("add_terms", {}).items():
                    if tid in by_id:
                        by_id[tid]["concepts"].extend(concepts)
                self.save_taxonomy(tax)
                for ct in custom.get("classification_terms", []):
                    self.add_classification_phrase(ct["term"], ct.get("doc_kind", "contributo"))
                old_tax.rename(old_tax.with_suffix(".json.migrado"))
            except (OSError, ValueError, KeyError):
                pass


class ConfigError(Exception):
    pass


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, "utf-8")
    os.replace(tmp, path)
