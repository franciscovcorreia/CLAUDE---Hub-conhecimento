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


_FWD = re.compile(r"^\s*-{2,}\s*(forwarded message|mensagem reencaminhada)", re.I)
_ORIG = re.compile(r"^\s*(-{2,}\s*(original message|mensagem original)|_{8,}\s*$)", re.I)
_WROTE = re.compile(r"^\s*(?:em|on)\s+(?P<when>.{3,120}?),?\s+(?P<who>[^,]{2,120}?)\s+(?:escreveu|wrote)\s*:\s*$", re.I)
_HDR = re.compile(r"^\s*\*?(?P<k>de|from|enviada|enviado|sent|data|date|para|to|cc|assunto|subject)\s*:\*?\s*(?P<v>.*)$", re.I)


def _who(value: str) -> str:
    """Nome indicado num cabeçalho citado («Nome <endereço>», «"Nome" <endereço>» ou só o endereço)."""
    v = value.strip().strip("*").strip()
    m = re.match(r'^"?([^"<]+?)"?\s*(?:<([^>]+)>|\[mailto:([^\]]+)\])?\s*$', v)
    if m and m.group(1).strip() and "@" not in m.group(1):
        return m.group(1).strip()
    m = re.search(r"[\w.+-]+@[\w.-]+", v)
    return m.group(0) if m else v


def quoted_blocks(quoted: str) -> list[dict]:
    """Divide o texto citado em blocos, cada um com o autor e a data INDICADOS no próprio texto (cabeçalhos
    «De:/From:», linhas «Em ..., X escreveu:») e o tipo (citado ou reencaminhado). A indicação não é verificada."""
    blocks: list[dict] = []
    cur = {"tipo": "citado", "autor": "", "data": "", "linhas": []}
    in_header = False

    def push(new_tipo):
        nonlocal cur
        if any(ln.strip() for ln in cur["linhas"]) or cur["autor"]:
            blocks.append(cur)
        cur = {"tipo": new_tipo, "autor": "", "data": "", "linhas": []}

    for raw in quoted.split("\n"):
        ln = re.sub(r"^\s*(?:>\s?)+", "", raw)
        if _FWD.search(ln):
            push("reencaminhado")
            in_header = True
            continue
        if _ORIG.search(ln):
            push("citado")
            in_header = True
            continue
        m = _WROTE.match(ln)
        if m:
            push("citado")
            cur["autor"], cur["data"] = _who(m.group("who")), m.group("when").strip()
            in_header = False
            continue
        h = _HDR.match(ln)
        if h and (in_header or h.group("k").lower() in ("de", "from")):
            k = h.group("k").lower()
            if k in ("de", "from"):
                if any(x.strip() for x in cur["linhas"]):
                    push(cur["tipo"])
                cur["autor"] = _who(h.group("v"))
                in_header = True
            elif k in ("enviada", "enviado", "sent", "data", "date"):
                cur["data"] = h.group("v").strip()
            continue
        if in_header and not ln.strip():
            in_header = False
            continue
        in_header = False
        cur["linhas"].append(ln)
    push("citado")
    out = []
    for b in blocks:
        text = clean_text("\n".join(b["linhas"]))
        if text:
            out.append({"tipo": b["tipo"], "autor": b["autor"], "data": b["data"], "texto": text})
    return out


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
        for b in quoted_blocks(quoted):
            what = "texto reencaminhado" if b["tipo"] == "reencaminhado" else "texto citado de mensagem anterior"
            who = (f"; autor indicado no texto: {b['autor']} (não verificado)" if b["autor"]
                   else "; autor original não indicado")
            for p in b["texto"].split("\n\n"):
                p = clean_text(p)
                if len(p) >= 2 and not _GREETING.match(fold(p)):
                    segs.append(Segment(
                        kind="email_citado", text=p, heading=subject, author=b["autor"], author_role="autor_citado",
                        location=f"{loc}; {what}{who}",
                        extra={"tipo_citacao": b["tipo"], "autor_indicado": b["autor"], "data_indicada": b["data"],
                               "verificado": False}))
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
