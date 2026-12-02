"""Extração de mensagens Outlook .MSG (formato OLE/CFB) com olefile.

Lê diretamente as propriedades MAPI (MS-OXMSG): assunto, remetente,
destinatários, datas, corpo (texto ou HTML) e anexos.
"""
from __future__ import annotations

import struct
from datetime import datetime, timedelta

from ..core.models import ExtractedDocument, ExtractionError
from .email_common import body_segments, headers_from_transport, html_to_text, thread_key

PR_SUBJECT = 0x0037
PR_SENDER_NAME = 0x0C1A
PR_SENDER_EMAIL = 0x0C1F
PR_SENT_REPRESENTING_NAME = 0x0042
PR_SMTP_SENDER = 0x5D01
PR_DISPLAY_TO = 0x0E04
PR_DISPLAY_CC = 0x0E03
PR_BODY = 0x1000
PR_HTML = 0x1013
PR_TRANSPORT_HEADERS = 0x007D
PR_CONVERSATION_TOPIC = 0x0070
PR_CLIENT_SUBMIT_TIME = 0x0039
PR_MESSAGE_DELIVERY_TIME = 0x0E06
PR_ATTACH_LONG_FILENAME = 0x3707
PR_ATTACH_FILENAME = 0x3704
PR_ATTACH_DATA = 0x3701


def _filetime(value: int) -> str:
    if not value:
        return ""
    try:
        dt = datetime(1601, 1, 1) + timedelta(microseconds=value // 10)
    except OverflowError:
        return ""
    return dt.isoformat(timespec="seconds") + "Z"


class _Msg:
    def __init__(self, ole, prefix: list[str]):
        self.ole = ole
        self.prefix = prefix

    def _stream(self, name: str) -> bytes | None:
        path = self.prefix + [name]
        if self.ole.exists("/".join(path)):
            return self.ole.openstream(path).read()
        return None

    def string(self, prop: int) -> str:
        data = self._stream(f"__substg1.0_{prop:04X}001F")
        if data is not None:
            return data.decode("utf-16-le", "replace").rstrip("\x00").strip()
        data = self._stream(f"__substg1.0_{prop:04X}001E")
        if data is not None:
            return data.decode("cp1252", "replace").rstrip("\x00").strip()
        return ""

    def binary(self, prop: int) -> bytes | None:
        return self._stream(f"__substg1.0_{prop:04X}0102")

    def fixed_props(self, header: int) -> dict[int, bytes]:
        data = self._stream("__properties_version1.0")
        out: dict[int, bytes] = {}
        if not data:
            return out
        for off in range(header, len(data) - 15, 16):
            tag, _flags = struct.unpack_from("<II", data, off)
            out[tag >> 16] = data[off + 8:off + 16]
        return out


def extract(path: str, ctx=None) -> ExtractedDocument:
    import olefile

    if not olefile.isOleFile(path):
        raise ExtractionError("O ficheiro .msg não é um contentor OLE válido.")
    try:
        ole = olefile.OleFileIO(path)
    except Exception as e:  # noqa: BLE001
        raise ExtractionError(f"Mensagem Outlook ilegível: {e}") from e
    with ole:
        m = _Msg(ole, [])
        subject = m.string(PR_SUBJECT)
        name = m.string(PR_SENDER_NAME) or m.string(PR_SENT_REPRESENTING_NAME)
        email = m.string(PR_SMTP_SENDER) or m.string(PR_SENDER_EMAIL)
        if email and "@" not in email:
            email = ""  # endereço interno Exchange (X.500): não é útil para identificação
        sender = f"{name} <{email}>" if name and email else (name or email)
        hdr = headers_from_transport(m.string(PR_TRANSPORT_HEADERS))
        topic = m.string(PR_CONVERSATION_TOPIC)
        to = m.string(PR_DISPLAY_TO)
        cc = m.string(PR_DISPLAY_CC)
        fixed = m.fixed_props(32)
        date = ""
        for prop in (PR_CLIENT_SUBMIT_TIME, PR_MESSAGE_DELIVERY_TIME):
            if prop in fixed:
                date = _filetime(struct.unpack("<Q", fixed[prop])[0])
                if date:
                    break
        body = m.string(PR_BODY)
        if not body:
            html = m.binary(PR_HTML)
            if html:
                body = html_to_text(html.decode("utf-8", "replace"))
        segs, info = body_segments(body, sender, date, subject)
        attachments: list[tuple[str, bytes]] = []
        names: list[str] = []
        for entry in ole.listdir(streams=False, storages=True):
            if len(entry) == 1 and entry[0].startswith("__attach_version1.0_"):
                a = _Msg(ole, [entry[0]])
                fname = a.string(PR_ATTACH_LONG_FILENAME) or a.string(PR_ATTACH_FILENAME)
                data = a.binary(PR_ATTACH_DATA)
                if fname:
                    names.append(fname)
                    if data:
                        attachments.append((fname, data))
    for s in segs:
        s.extra.update({"para": to, "cc": cc})
    return ExtractedDocument(title=subject, author=sender, subject=subject, created=date, modified=date,
                             header_text=subject, segments=segs, attachments=attachments,
                             notes=([f"Removido: {', '.join(info['partes_removidas'])}"] if info["partes_removidas"] else []),
                             extractor="msg-olefile",
                             extra={"para": to, "cc": cc, "anexos": names, "message_id": hdr.get("message-id", ""),
                                    "in_reply_to": hdr.get("in-reply-to", ""), "references": hdr.get("references", ""),
                                    "conversa": thread_key(hdr.get("message-id", ""), hdr.get("in-reply-to", ""),
                                                           hdr.get("references", ""), topic or subject), **info})
