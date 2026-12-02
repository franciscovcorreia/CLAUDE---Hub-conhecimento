"""Taxonomia temática aberta, com conceitos equivalentes em PT-PT e inglês."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .text import fold


def _is_acronym(term: str) -> bool:
    letters = [c for c in term if c.isalpha()]
    return bool(letters) and term == term.upper() and len(term) <= 12 and " " not in term.strip()


@dataclass
class ThemeHit:
    theme_id: str
    score: int
    terms: list[str]


class Taxonomy:
    def __init__(self, data: dict):
        self.themes = data.get("themes", [])
        self.labels = {t["id"]: t["label"] for t in self.themes}
        self._folded: dict[str, tuple[re.Pattern, dict[str, str]]] = {}
        self._acr: dict[str, re.Pattern] = {}
        self._concept_of: dict[str, list[str]] = {}
        self._themes_of_term: dict[str, list[str]] = {}
        self.by_id = {t["id"]: t for t in self.themes}
        self.known_keys: set[str] = set()
        for t in self.themes:
            folded_terms: dict[str, str] = {}
            acr_terms: list[str] = []
            for concept in t.get("concepts", []):
                variants = [v for v in concept if v and v.strip()]
                for v in variants:
                    self.known_keys.add(fold(v))
                    self._themes_of_term.setdefault(fold(v), [])
                    if t["id"] not in self._themes_of_term[fold(v)]:
                        self._themes_of_term[fold(v)].append(t["id"])
                    if _is_acronym(v):
                        acr_terms.append(v)
                    else:
                        folded_terms[fold(v)] = v
                    self._concept_of.setdefault(fold(v), [])
                    for w in variants:
                        if w not in self._concept_of[fold(v)]:
                            self._concept_of[fold(v)].append(w)
            if folded_terms:
                alts = sorted(folded_terms, key=len, reverse=True)
                pat = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(a) for a in alts) + r")(?!\w)")
                self._folded[t["id"]] = (pat, folded_terms)
            if acr_terms:
                alts = sorted(set(acr_terms), key=len, reverse=True)
                self._acr[t["id"]] = re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(a) for a in alts) + r")(?![\w-])")

    def label(self, theme_id: str) -> str:
        return self.labels.get(theme_id, theme_id)

    def match(self, text: str) -> list[ThemeHit]:
        if not text:
            return []
        ft = fold(text)
        hits = []
        for t in self.themes:
            tid = t["id"]
            found: dict[str, int] = {}
            if tid in self._folded:
                pat, mapping = self._folded[tid]
                for m in pat.finditer(ft):
                    term = mapping.get(m.group(0), m.group(0))
                    found[term] = found.get(term, 0) + 1
            if tid in self._acr:
                for m in self._acr[tid].finditer(text):
                    found[m.group(0)] = found.get(m.group(0), 0) + 1
            if found:
                hits.append(ThemeHit(tid, sum(found.values()), sorted(found, key=lambda k: -found[k])))
        return hits

    def descendants(self, theme_id: str) -> list[str]:
        """O tema e todos os seus subtemas (qualquer profundidade)."""
        out, stack = [], [theme_id]
        while stack:
            tid = stack.pop()
            if tid in out:
                continue
            out.append(tid)
            stack.extend(t["id"] for t in self.themes if t.get("parent") == tid)
        return out

    def is_broad(self, phrase: str) -> bool:
        """Conceito principal de um tema (o primeiro conceito, ou o que contém o nome do tema).

        Pesquisar o conceito principal equivale a pesquisar o tema; por isso pode ser alargado aos conceitos
        próximos. Conceitos específicos (por exemplo, um ato legislativo) só são alargados sem resultados diretos.
        """
        f = fold(phrase)
        for tid in self._themes_of_term.get(f, []):
            t = self.by_id[tid]
            concepts = t.get("concepts", [])
            if concepts and f in {fold(v) for v in concepts[0]}:
                return True
            label_words = set(re.findall(r"\w+", fold(t["label"])))
            for c in concepts:
                variants = {fold(v) for v in c}
                if f not in variants:
                    continue
                if fold(t["label"]) in variants:
                    return True
                # um termo do conceito faz parte do nome do tema (ex.: «satélites» em «… por satélite»)
                # (só para palavras com 4 ou mais letras: siglas curtas como «6G» designam conceitos específicos)
                if any(set(re.findall(r"\w+", v)) and set(re.findall(r"\w+", v)) <= label_words
                       and min(len(w) for w in re.findall(r"\w+", v)) >= 4 for v in variants):
                    return True
        return False

    def themes_of(self, phrase: str) -> list[str]:
        return list(self._themes_of_term.get(fold(phrase), []))

    def definition(self, theme_id: str) -> str:
        return self.by_id.get(theme_id, {}).get("definition", "")

    def proximity_concepts(self, theme_ids: list[str], exclude: list[str]) -> list[tuple[str, list[str]]]:
        """Outros conceitos dos mesmos temas (relação de proximidade). Devolve (tema, termos)."""
        ex = {fold(x) for x in exclude}
        out = []
        for tid in theme_ids:
            for c in self.by_id.get(tid, {}).get("concepts", []):
                if not any(fold(v) in ex for v in c):
                    out.append((tid, c))
        return out

    def related_concepts(self, theme_ids: list[str], exclude: list[str]) -> list[tuple[str, list[str]]]:
        """Conceitos dos temas relacionados (relação conceptual mais fraca)."""
        ex = {fold(x) for x in exclude}
        out = []
        seen = set(theme_ids)
        for tid in theme_ids:
            for rel in self.by_id.get(tid, {}).get("related", []):
                if rel in seen or rel not in self.by_id:
                    continue
                seen.add(rel)
                for c in self.by_id[rel].get("concepts", []):
                    if not any(fold(v) in ex for v in c):
                        out.append((rel, c))
        return out

    def concept_variants(self, phrase: str) -> list[str]:
        return list(self._concept_of.get(fold(phrase), []))

    def find_concepts_in_query(self, query: str) -> list[tuple[int, int, list[str]]]:
        """Devolve (início, fim, variantes) para expressões da taxonomia presentes na pesquisa.

        A comparação é feita palavra a palavra sobre a pesquisa normalizada,
        escolhendo sempre a expressão mais longa.
        """
        words = [(m.start(), m.end(), fold(m.group(0))) for m in re.finditer(r"[\w,.-]+", query)]
        out = []
        i = 0
        while i < len(words):
            best = None
            for j in range(min(len(words), i + 8), i, -1):
                phrase = " ".join(w[2] for w in words[i:j]).strip(",.")
                if phrase in self._concept_of:
                    best = (words[i][0], words[j - 1][1], self._concept_of[phrase], j)
                    break
            if best:
                out.append(best[:3])
                i = best[3]
            else:
                i += 1
        return out
