"""Identificação de autores autorizados.

Regras principais (ver docs/ARQUITETURA.md):
- a correspondência é feita sobre o nome normalizado (sem acentos, maiúsculas
  ou pontuação), nunca por aproximação difusa;
- as iniciais só correspondem quando o campo de autor contém exatamente as
  iniciais configuradas para essa pessoa;
- nomes genéricos ("Utilizador", "Windows User", ...) são tratados como autoria
  desconhecida;
- um nome não reconhecido é "não autorizado", e nunca é atribuído a ninguém.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .text import fold, name_key

AUTORIZADO = "autorizado"
NAO_AUTORIZADO = "nao_autorizado"
DESCONHECIDO = "desconhecido"

STATUS_LABELS = {
    AUTORIZADO: "Autor autorizado",
    NAO_AUTORIZADO: "Autor não autorizado",
    DESCONHECIDO: "Autoria desconhecida",
}

_EMAIL_RE = re.compile(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+")


@dataclass(frozen=True)
class AuthorMatch:
    status: str
    author_id: str | None = None
    display: str | None = None
    method: str = ""
    kind: str | None = None

    @property
    def authorized(self) -> bool:
        return self.status == AUTORIZADO


UNKNOWN = AuthorMatch(DESCONHECIDO)


class AuthorRegistry:
    def __init__(self, authors: list[dict], generic_names: list[str] | None = None,
                 allow_middle_names: bool = False):
        self.authors = {a["id"]: a for a in authors}
        self.allow_middle_names = allow_middle_names
        self.generic = {name_key(g) for g in (generic_names or [])}
        self._names: dict[str, tuple[str, str]] = {}
        self._first_last: dict[str, str] = {}
        self._initials: dict[str, str] = {}
        self._emails: dict[str, str] = {}
        ambiguous_fl: set[str] = set()
        for a in authors:
            aid = a["id"]
            self._names[name_key(a["name"])] = (aid, "nome exato")
            for al in a.get("aliases", []) or []:
                if al.strip():
                    self._names.setdefault(name_key(al), (aid, "variante configurada"))
            for ini in a.get("initials", []) or []:
                k = re.sub(r"[^a-z]", "", fold(ini))
                if k:
                    self._initials[k] = aid
            for em in a.get("emails", []) or []:
                if em.strip():
                    self._emails[em.strip().casefold()] = aid
            parts = name_key(a["name"]).split()
            if a.get("kind", "pessoa") == "pessoa" and len(parts) >= 2:
                fl = f"{parts[0]} {parts[-1]}"
                if fl in self._first_last and self._first_last[fl] != aid:
                    ambiguous_fl.add(fl)
                self._first_last[fl] = aid
        for fl in ambiguous_fl:
            self._first_last.pop(fl, None)

    def _result(self, aid: str, method: str) -> AuthorMatch:
        a = self.authors[aid]
        return AuthorMatch(AUTORIZADO, aid, a["name"], method, a.get("kind", "pessoa"))

    @staticmethod
    def candidates(raw: str) -> tuple[list[str], list[str]]:
        raw = raw.strip()
        emails = [e.casefold() for e in _EMAIL_RE.findall(raw)]
        name = _EMAIL_RE.sub(" ", raw)
        name = re.sub(r"[<>\"']", " ", name).strip()
        cands = []
        if name:
            cands.append(name)
            no_paren = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", name).strip()
            if no_paren and no_paren != name:
                cands.append(no_paren)
            for c in list(cands):
                if c.count(",") == 1:
                    last, first = [p.strip() for p in c.split(",")]
                    if last and first:
                        cands.append(f"{first} {last}")
        return cands, emails

    def match(self, raw: str | None) -> AuthorMatch:
        if not raw or not raw.strip():
            return UNKNOWN
        cands, emails = self.candidates(raw)
        meaningful = False
        for c in cands:
            k = name_key(c)
            if not k or k in self.generic:
                continue
            meaningful = True
            if k in self._names:
                aid, method = self._names[k]
                return self._result(aid, method)
        for em in emails:
            if em in self._emails:
                return self._result(self._emails[em], "endereço de e-mail configurado")
        for c in cands:
            stripped = c.strip()
            if re.fullmatch(r"(?:[A-Za-zÀ-ÿ]\.?\s?){2,4}", stripped) and stripped.upper() == stripped:
                k = re.sub(r"[^a-z]", "", fold(stripped))
                if k in self._initials:
                    return self._result(self._initials[k], "iniciais configuradas")
        if self.allow_middle_names:
            for c in cands:
                parts = name_key(c).split()
                if len(parts) >= 3:
                    fl = f"{parts[0]} {parts[-1]}"
                    if fl in self._first_last:
                        return self._result(self._first_last[fl], "nome próprio e apelido (com nomes intermédios)")
        if not meaningful and not emails:
            return UNKNOWN
        return AuthorMatch(NAO_AUTORIZADO, method="sem correspondência na lista")
