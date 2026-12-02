"""Arquivos Outlook PST/OST (componente opcional).

A leitura usa a biblioteca local libpff (módulo Python `pypff`), quando
instalada. Não existe nesta versão um leitor PST testado com ficheiros reais;
ver docs/LIMITACOES.md. Alternativa recomendada: exportar as mensagens
relevantes do Outlook para .msg ou .eml (arrastar para uma pasta), que são
lidas e testadas.
"""
from __future__ import annotations

from ..core.models import ExtractedDocument, ExtractionUnavailable, Segment
from ..core.text import clean_text
from .email_common import split_body


def extract(path: str, ctx=None) -> ExtractedDocument:  # pragma: no cover - depende de pypff
    try:
        import pypff  # type: ignore
    except ImportError as e:
        raise ExtractionUnavailable(
            "Leitura de PST/OST indisponível: requer o componente local opcional libpff (pypff). "
            "Alternativa: exportar as mensagens do Outlook para .msg ou .eml.") from e
    f = pypff.file()
    f.open(path)
    segs: list[Segment] = []
    try:
        def walk(folder, trail):
            for i in range(folder.number_of_sub_messages):
                m = folder.get_sub_message(i)
                subject = clean_text(m.subject or "")
                sender = clean_text(m.sender_name or "")
                date = m.client_submit_time.isoformat(timespec="seconds") if m.client_submit_time else ""
                body = m.plain_text_body or b""
                if isinstance(body, bytes):
                    body = body.decode("utf-8", "replace")
                own, _q, _r = split_body(body)
                for p in own.split("\n\n"):
                    p = clean_text(p)
                    if len(p) >= 2:
                        segs.append(Segment(kind="email_corpo", text=p, author=sender, author_role="remetente",
                                            date=date, heading=subject,
                                            location=f"Outlook: {' › '.join(trail)} › «{subject}»"))
            for j in range(folder.number_of_sub_folders):
                sf = folder.get_sub_folder(j)
                walk(sf, trail + [sf.name or "?"])

        walk(f.get_root_folder(), [])
    finally:
        f.close()
    return ExtractedDocument(segments=segs, extractor="pypff", partial=True,
                             notes=["PST/OST: anexos não extraídos nesta versão."])
