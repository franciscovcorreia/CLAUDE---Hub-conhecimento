"""Leitura segura de pacotes Office Open XML (DOCX, XLSX, PPTX)."""
from __future__ import annotations

import posixpath
import zipfile
from datetime import datetime, timezone

from lxml import etree

from ..core.models import ExtractionError

# Sem resolução de entidades nem acesso à rede (proteção contra XXE).
PARSER = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True, recover=True)
MAX_PART_BYTES = 400 * 1024 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024 * 1024

R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"


def open_zip(path: str) -> zipfile.ZipFile:
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        raise ExtractionError("Ficheiro danificado ou não é um pacote Office Open XML válido "
                              "(pode estar protegido por palavra-passe).") from e
    total = sum(i.file_size for i in z.infolist())
    if total > MAX_TOTAL_BYTES:
        z.close()
        raise ExtractionError("Conteúdo descomprimido demasiado grande (proteção contra ficheiros malformados).")
    return z


def has_part(z: zipfile.ZipFile, name: str) -> bool:
    try:
        z.getinfo(name)
        return True
    except KeyError:
        return False


def read_bytes(z: zipfile.ZipFile, name: str) -> bytes | None:
    try:
        info = z.getinfo(name)
    except KeyError:
        return None
    if info.file_size > MAX_PART_BYTES:
        raise ExtractionError(f"Parte interna demasiado grande: {name}")
    return z.read(info)


def read_xml(z: zipfile.ZipFile, name: str):
    data = read_bytes(z, name)
    if data is None:
        return None
    try:
        return etree.fromstring(data, PARSER)
    except etree.XMLSyntaxError:
        return None


def localname(el) -> str:
    tag = el.tag
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def attr(el, name: str, default: str = "") -> str:
    """Atributo pelo nome local, independentemente do espaço de nomes."""
    if name in el.attrib:
        return el.attrib[name]
    for k, v in el.attrib.items():
        if k.rsplit("}", 1)[-1] == name:
            return v
    return default


def rid(el) -> str:
    """Atributo r:id (relação), distinto do atributo id simples."""
    return el.get(f"{{{R_NS}}}id", "")


def rels_path(part: str) -> str:
    d, f = posixpath.split(part)
    return posixpath.join(d, "_rels", f + ".rels")


def relationships(z: zipfile.ZipFile, part: str) -> list[tuple[str, str, str]]:
    """Lista (rId, tipo, parte de destino absoluta) das relações de uma parte."""
    root = read_xml(z, rels_path(part))
    if root is None:
        return []
    base = posixpath.dirname(part)
    out = []
    for rel in root:
        if localname(rel) != "Relationship" or attr(rel, "TargetMode") == "External":
            continue
        target = attr(rel, "Target")
        if target.startswith("/"):
            full = target.lstrip("/")
        else:
            full = posixpath.normpath(posixpath.join(base, target))
        out.append((attr(rel, "Id"), attr(rel, "Type"), full))
    return out


def rel_targets(z, part: str, type_suffix: str) -> list[str]:
    return [t for _, ty, t in relationships(z, part) if ty.endswith(type_suffix)]


def main_part(z, default: str) -> str:
    for _, ty, t in relationships(z, ""):
        if ty.endswith("/officeDocument"):
            return t
    return default


def all_text(el) -> str:
    return "".join(t.text or "" for t in el.iter() if localname(t) == "t")


def core_properties(z) -> dict:
    out = {}
    root = read_xml(z, "docProps/core.xml")
    if root is not None:
        for el in root:
            ln = localname(el)
            val = (el.text or "").strip()
            if val:
                out[ln] = val
    app = read_xml(z, "docProps/app.xml")
    if app is not None:
        for el in app:
            ln = localname(el)
            if ln in ("Company", "Pages", "Slides", "Application", "Manager") and (el.text or "").strip():
                out[ln] = el.text.strip()
    return out


def iso_date(value: str | None) -> str:
    """Normaliza datas ISO 8601 (devolve cadeia vazia se não for possível)."""
    if not value:
        return ""
    v = value.strip()
    try:
        dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return v[:25]
    if dt.year < 1980:
        return ""
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt.isoformat(timespec="seconds") + "Z"
    return dt.isoformat(timespec="seconds")
