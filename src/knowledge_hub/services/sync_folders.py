"""Deteção de pastas sincronizadas (OneDrive, SharePoint, Dropbox, Google Drive, iCloud, Box).

A aplicação não comunica com a rede, mas um cliente de sincronização instalado no posto pode copiar para a cloud
qualquer ficheiro gravado numa pasta sincronizada, independentemente da aplicação. Se a base de dados, as cópias
de segurança, os ficheiros temporários ou as exportações ficarem numa dessas pastas, os excertos extraídos dos
documentos podem sair do computador. Esta deteção é heurística (variáveis de ambiente do OneDrive e nomes
habituais das pastas) e serve para avisar, não para garantir.
"""
from __future__ import annotations

import os
from pathlib import Path

_ENV = ("OneDrive", "OneDriveCommercial", "OneDriveConsumer")
_NAMES = (
    ("onedrive", "OneDrive"),
    ("sharepoint", "SharePoint"),
    ("dropbox", "Dropbox"),
    ("google drive", "Google Drive"),
    ("googledrive", "Google Drive"),
    ("my drive", "Google Drive"),
    ("o meu disco", "Google Drive"),
    ("icloud drive", "iCloud"),
    ("iclouddrive", "iCloud"),
    ("box sync", "Box"),
    ("nextcloud", "Nextcloud"),
    ("owncloud", "ownCloud"),
)


def _norm(p) -> str:
    try:
        p = Path(p).expanduser().resolve()
    except (OSError, RuntimeError):
        p = Path(p)
    return str(p).replace("\\", "/").lower().rstrip("/")


def detect(path) -> str | None:
    """Nome do serviço de sincronização provável para «path», ou None."""
    if not path:
        return None
    target = _norm(path)
    for var in _ENV:
        root = os.environ.get(var)
        if root:
            r = _norm(root)
            if target == r or target.startswith(r + "/"):
                return "SharePoint" if var == "OneDriveCommercial" else "OneDrive"
    for part in target.split("/"):
        for key, name in _NAMES:
            if part == key or part.startswith(key + " -") or part.startswith(key + "-") or part.startswith(key + " ("):
                return name
    return None


def warning_for_data(path) -> str:
    """Aviso para a pasta de dados da aplicação (base de dados, cópias, registos, temporários)."""
    svc = detect(path)
    if not svc:
        return ""
    return (f"A pasta de dados da aplicação parece estar numa pasta sincronizada ({svc}): {path}. A base de dados, "
            "as cópias de segurança e os temporários contêm excertos dos documentos e podem ser copiados para a "
            "cloud pelo cliente de sincronização, independentemente da aplicação. Recomenda-se usar "
            "%LOCALAPPDATA%\\KnowledgeHub ou uma unidade cifrada não sincronizada.")


def warning_for_library(path) -> str:
    """Aviso para uma pasta de documentos acrescentada à biblioteca."""
    svc = detect(path)
    if not svc:
        return ""
    return (f"Esta pasta parece estar sincronizada ({svc}). A aplicação lê os documentos localmente e não envia "
            "nada, mas os ficheiros já estão sujeitos à sincronização desse serviço. Se o cliente usar «ficheiros "
            "a pedido», a leitura pode obrigar a descarregá-los. Confirme que a utilização desta pasta é "
            "compatível com as regras de classificação da informação.")


def warning_for_export(path) -> str:
    """Aviso para um ficheiro exportado (CSV, HTML) gravado numa pasta sincronizada."""
    svc = detect(path)
    if not svc:
        return ""
    return (f"O ficheiro exportado foi gravado numa pasta sincronizada ({svc}) e pode ser copiado para a cloud. "
            "Contém excertos dos documentos.")


__all__ = ["detect", "warning_for_data", "warning_for_library", "warning_for_export"]
