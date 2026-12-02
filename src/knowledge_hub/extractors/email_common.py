"""Tratamento comum de mensagens de correio: separação de texto próprio, texto
citado, assinaturas e avisos de confidencialidade."""
from __future__ import annotations

import re

from ..core.models import Segment
from ..core.text import clean_text, fold

_QUOTE_START = [
    re.compile(r"^\s*>"),
    re.compile(r"^\s*-{2,}\s*(original message|mensagem original|forwarded message|mensagem reencaminhada)", re.I),
    re.compile(r"^\s*_{8,}\s*$"),
    re.compile(r"^\s*(em|on)\s.{5,200}(escreveu|wrote)\s*:\s*$", re.I),
]
_HEADER_FROM = re.compile(r"^\s*\*?(de|from)\s*:\*?\s*\S", re.I)
_HEADER_NEXT = re.compile(r"^\s*\*?(enviada|enviado|sent|data|date|para|to)\s*:", re.I)
_SIG_DELIM = re.compile(r"^--\s*$")
_CLOSINGS = re.compile(r"^\s*(com os (melhores )?cumprimentos|cumprimentos|melhores cumprimentos|atenciosamente|"
                       r"best regards|kind regards|regards|with best regards|obrigad[oa])[,.!]?\s*$", re.I)
_GREETING = re.compile(r"^\s*(ola|bom dia|boa tarde|boa noite|caros?( colegas?)?|caras?( colegas?)?|car[oa] [\w ]{1,30}|"
                       r"exm[oa]s?\.? [\w ]{1,40}|dear [\w ]{1,30}|hi|hello|good (morning|afternoon)( all)?|"
                       r"com os (melhores )?cumprimentos|melhores cumprimentos|cumprimentos|atenciosamente|"
                       r"best regards|kind regards|regards|obrigad[oa]|thanks|thank you)[,.!]?\s*$")
_DISCLAIMER = re.compile(
    r"(esta mensagem.{0,120}(confidencial|destinatario)|this (e-?mail|message).{0,120}(confidential|intended)|"
    r"aviso de confidencialidade|confidentiality (notice|warning)|antes de imprimir|"
    r"please consider the environment|disclaimer|informacao confidencial)")

HTML_TAGS = re.compile(r"<[^>]+>")


def split_body(text: str) -> tuple[str, str, list[str]]:
    """Devolve (texto próprio, texto citado, partes removidas)."""
    lines = clean_text(text).split("\n")
    idx = len(lines)
    for i, ln in enumerate(lines):
        if any(p.search(ln) for p in _QUOTE_START):
            idx = i
            break
        if _HEADER_FROM.search(ln) and any(_HEADER_NEXT.search(x) for x in lines[i + 1:i + 5]):
            idx = i
            break
    own, quoted = lines[:idx], lines[idx:]
    removed: list[str] = []
    for i, ln in enumerate(own):
        if _SIG_DELIM.match(ln):
            removed.append("assinatura")
            own = own[:i]
            break
    for i, ln in enumerate(own):
        if _CLOSINGS.match(ln) and len(own) - i <= 10:
            removed.append("assinatura")
            own = own[:i + 1]
            break
    paras = "\n".join(own).split("\n\n")
    kept = []
    for p in paras:
        if _DISCLAIMER.search(fold(p)):
            removed.append("aviso de confidencialidade")
            continue
        kept.append(p)
    q_paras = [p for p in "\n".join(quoted).split("\n\n") if not _DISCLAIMER.search(fold(p))]
    return clean_text("\n\n".join(kept)), clean_text("\n\n".join(q_paras)), removed


def body_segments(text: str, sender: str, date: str, subject: str) -> tuple[list[Segment], dict]:
    own, quoted, removed = split_body(text)
    segs = []
    loc = f"Mensagem «{subject}»" if subject else "Mensagem de e-mail"
    for p in own.split("\n\n"):
        p = clean_text(p)
        if len(p) >= 2 and not _GREETING.match(fold(p)):
            segs.append(Segment(kind="email_corpo", text=p, author=sender, author_role="remetente",
                                date=date, heading=subject, location=f"{loc}; corpo da mensagem"))
    if quoted:
        q = re.sub(r"^\s*>+ ?", "", quoted, flags=re.M)
        for p in clean_text(q).split("\n\n"):
            p = clean_text(p)
            if len(p) >= 2:
                segs.append(Segment(kind="email_citado", text=p, heading=subject,
                                    location=f"{loc}; texto citado de mensagem anterior"))
    return segs, {"partes_removidas": sorted(set(removed))}


def html_to_text(html: str) -> str:
    from .textlike import html_text
    return html_text(html)[0]


_SUBJ_PREFIX = re.compile(r"^\s*((re|res|fw|fwd|enc|tr|r|aw|wg|rv)\s*(\[\d+\])?\s*:\s*)+", re.I)
_MSGID = re.compile(r"<[^<>\s]+>")


def normalized_subject(subject: str) -> str:
    return fold(_SUBJ_PREFIX.sub("", subject or "")).strip()


def thread_key(message_id: str, in_reply_to: str, references: str, subject: str) -> str:
    """Chave de conversa: raiz da cadeia References, In-Reply-To, Message-ID ou, em último caso, o assunto."""
    refs = _MSGID.findall(references or "")
    if refs:
        return "id:" + refs[0].lower()
    irt = _MSGID.findall(in_reply_to or "")
    if irt:
        return "id:" + irt[0].lower()
    mid = _MSGID.findall(message_id or "")
    subj = normalized_subject(subject)
    if mid:
        return "id:" + mid[0].lower()
    return "assunto:" + subj if subj else ""


def headers_from_transport(text: str) -> dict:
    """Extrai Message-ID, In-Reply-To e References de cabeçalhos de transporte (MSG)."""
    out = {}
    for name in ("Message-ID", "In-Reply-To", "References"):
        m = re.search(r"^" + name + r":\s*(.+(?:\r?\n[ \t].+)*)", text or "", re.I | re.M)
        if m:
            out[name.lower()] = re.sub(r"\s+", " ", m.group(1)).strip()
    return out
