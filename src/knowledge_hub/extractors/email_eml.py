"""Extração de mensagens EML (RFC 822/MIME) com a biblioteca padrão do Python."""
from __future__ import annotations

import re
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses, parsedate_to_datetime

from ..core.models import ExtractedDocument, ExtractionError
from .email_common import body_segments, html_to_text, thread_key


def _date_iso(value: str | None) -> str:
    if not value:
        return ""
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        return ""
    if dt is None:
        return ""
    if dt.tzinfo is not None:
        from datetime import timezone
        return dt.astimezone(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds") + "Z"
    return dt.isoformat(timespec="seconds")


def _decode_bytes(raw: bytes, declared: str | None = None) -> str:
    """Descodifica texto de correio: codificação declarada, depois UTF-8 e cp1252 (mensagens sem indicação)."""
    for enc in ([declared] if declared else []) + ["utf-8", "cp1252"]:
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("latin-1", "replace")


def _part_text(part) -> str:
    raw = part.get_payload(decode=True)
    if raw is None:
        return part.get_content()
    return _decode_bytes(raw, part.get_content_charset())


def _raw_header(data: bytes, name: str) -> str | None:
    """Cabeçalho lido diretamente dos bytes (para cabeçalhos com acentos sem codificação MIME)."""
    m = re.search(rb"^" + name.encode() + rb":[ \t]*(.*(?:\r?\n[ \t].*)*)", data.split(b"\r\n\r\n")[0].split(b"\n\n")[0],
                  re.I | re.M)
    if not m:
        return None
    value = re.sub(rb"\r?\n[ \t]+", b" ", m.group(1)).strip()
    if b"=?" in value:  # palavras codificadas MIME: deixar o analisador normal tratar
        return None
    return _decode_bytes(value)


def _clean_header(msg, data: bytes, name: str) -> str:
    value = str(msg.get(name, "") or "")
    if any(ch == "\ufffd" or "\udc80" <= ch <= "\udcff" for ch in value):
        raw = _raw_header(data, name)
        if raw is not None:
            return raw
    return value


def _fmt_addr(name: str, addr: str) -> str:
    if name and addr:
        return f"{name} <{addr}>"
    return name or addr


def extract(path: str, ctx=None) -> ExtractedDocument:
    try:
        with open(path, "rb") as fh:
            data = fh.read()
        msg = BytesParser(policy=policy.default).parsebytes(data)
    except Exception as e:  # noqa: BLE001
        raise ExtractionError(f"Mensagem de correio ilegível: {e}") from e
    subject = _clean_header(msg, data, "Subject").strip()
    from_list = getaddresses([_clean_header(msg, data, "From")])
    sender = _fmt_addr(*from_list[0]) if from_list else ""
    to = ", ".join(_fmt_addr(n, a) for n, a in getaddresses([str(v) for v in msg.get_all("To", [])]))
    cc = ", ".join(_fmt_addr(n, a) for n, a in getaddresses([str(v) for v in msg.get_all("Cc", [])]))
    date = _date_iso(str(msg.get("Date", "") or ""))
    body = ""
    try:
        part = msg.get_body(preferencelist=("plain", "html"))
        if part is not None:
            body = _part_text(part)
            if part.get_content_subtype() == "html":
                body = html_to_text(body)
    except Exception:  # noqa: BLE001
        body = ""
    segs, info = body_segments(body, sender, date, subject)
    attachments: list[tuple[str, bytes]] = []
    names = []
    for att in msg.iter_attachments():
        fname = att.get_filename() or ""
        if not fname:
            continue
        names.append(fname)
        try:
            data = att.get_payload(decode=True)
        except Exception:  # noqa: BLE001
            data = None
        if data:
            attachments.append((fname, data))
    mid = str(msg.get("Message-ID", "") or "")
    irt = str(msg.get("In-Reply-To", "") or "")
    refs = str(msg.get("References", "") or "")
    extra = {"para": to, "cc": cc, "message_id": mid, "in_reply_to": irt, "references": refs, "anexos": names,
             "conversa": thread_key(mid, irt, refs, subject), **info}
    for s in segs:
        s.extra.update({"para": to, "cc": cc})
    return ExtractedDocument(title=subject, author=sender, subject=subject, created=date, modified=date,
                             header_text=subject, segments=segs, attachments=attachments,
                             notes=([f"Removido: {', '.join(info['partes_removidas'])}"] if info["partes_removidas"] else []),
                             extractor="email-eml", extra=extra)
