"""Estruturas de dados partilhadas entre a extração, a indexação e a pesquisa."""
from __future__ import annotations

from dataclasses import dataclass, field

# Tipos de conteúdo ----------------------------------------------------------
KIND_LABELS = {
    "corpo": "Texto do documento",
    "titulo": "Título de secção",
    "tabela": "Célula de tabela",
    "cabecalho": "Cabeçalho ou rodapé",
    "nota_rodape": "Nota de rodapé",
    "comentario": "Comentário",
    "resposta": "Resposta a comentário",
    "insercao": "Texto acrescentado (controlo de alterações)",
    "eliminacao": "Texto eliminado (controlo de alterações)",
    "anotacao_pdf": "Anotação em PDF",
    "pagina_ocr": "Texto obtido por OCR",
    "celula": "Célula de folha de cálculo",
    "nota_celula": "Comentário ou nota de célula",
    "diapositivo": "Texto do diapositivo",
    "notas_orador": "Notas do orador",
    "email_corpo": "Mensagem de e-mail",
    "email_citado": "Texto citado em e-mail",
}

BODY_KINDS = {"corpo", "titulo", "tabela", "cabecalho", "nota_rodape", "pagina_ocr",
              "celula", "diapositivo", "notas_orador"}
COMMENT_KINDS = {"comentario", "resposta", "anotacao_pdf", "nota_celula"}
REVISION_KINDS = {"insercao", "eliminacao"}
EMAIL_KINDS = {"email_corpo", "email_citado"}

ROLE_LABELS = {
    "autor_documento": "Autor do documento (metadados)",
    "autor_comentario": "Autor do comentário",
    "autor_alteracao": "Autor da alteração",
    "remetente": "Remetente do e-mail",
    "autor_citado": "Autor indicado no texto citado (não verificado)",
    "": "Sem autoria identificada",
}

FAMILY_LABELS = {
    "word": "Word", "pdf": "PDF", "excel": "Excel", "powerpoint": "PowerPoint",
    "email": "E-mail", "texto": "Texto", "html": "HTML", "rtf": "RTF",
    "opendocument": "OpenDocument", "outlook": "Arquivo Outlook",
}


@dataclass
class Segment:
    kind: str
    text: str
    anchor_text: str = ""
    heading: str = ""
    author: str = ""
    author_role: str = ""
    date: str = ""
    page: int | None = None
    page_approx: bool = False
    slide: int | None = None
    sheet: str = ""
    cell: str = ""
    location: str = ""
    ref: str = ""
    parent_ref: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class ExtractedDocument:
    title: str = ""
    author: str = ""
    last_modified_by: str = ""
    company: str = ""
    subject: str = ""
    keywords: str = ""
    created: str = ""
    modified: str = ""
    page_count: int | None = None
    header_text: str = ""
    segments: list[Segment] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    partial: bool = False
    attachments: list[tuple[str, bytes]] = field(default_factory=list)
    extractor: str = ""
    extra: dict = field(default_factory=dict)

    def body_text(self, limit: int | None = None) -> str:
        parts = []
        total = 0
        for s in self.segments:
            if s.kind in BODY_KINDS or s.kind == "email_corpo":
                parts.append(s.text)
                total += len(s.text)
                if limit and total >= limit:
                    break
        return "\n".join(parts)


class ExtractionError(Exception):
    """Erro de leitura de um ficheiro (mensagem em PT-PT para o utilizador)."""


class ExtractionUnavailable(ExtractionError):
    """O formato exige um componente local opcional que não está instalado."""
