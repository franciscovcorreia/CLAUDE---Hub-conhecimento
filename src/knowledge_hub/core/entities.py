"""Reconhecimento local de entidades e referências normativas (dicionário + expressões regulares)."""
from __future__ import annotations

import re

_ENTITY_PATTERNS: dict[str, list[str]] = {
    "ANACOM": [r"\bANACOM\b"],
    "BEREC": [r"\bBEREC\b", r"\bORECE\b"],
    "CEPT": [r"\bCEPT\b"],
    "ECC": [r"\bECC\b"],
    "ETSI": [r"\bETSI\b"],
    "3GPP": [r"\b3GPP\b"],
    "UIT/ITU": [r"\bITU(?:-R|-T)?\b", r"\bUIT(?:-R|-T)?\b", r"União Internacional das Telecomunicações", r"International Telecommunication Union"],
    "Comissão Europeia": [r"Comiss[aã]o Europeia", r"European Commission", r"\bDG CNECT\b"],
    "Parlamento Europeu": [r"Parlamento Europeu", r"European Parliament"],
    "Conselho da UE": [r"Conselho da Uni[aã]o Europeia", r"Conselho da UE", r"Council of the (?:EU|European Union)"],
    "RSPG": [r"\bRSPG\b", r"Radio Spectrum Policy Group"],
    "ENISA": [r"\bENISA\b"],
    "ESA": [r"\bESA\b", r"Ag[eê]ncia Espacial Europeia", r"European Space Agency"],
    "EASA": [r"\bEASA\b"],
    "CNPD": [r"\bCNPD\b"],
    "Gabinete Europeu da IA": [r"\bAI Office\b", r"Gabinete Europeu (?:da|para a) (?:IA|Intelig[eê]ncia Artificial)"],
    "OCDE": [r"\bOCDE\b", r"\bOECD\b"],
    "GSMA": [r"\bGSMA\b"],
    "Governo": [r"\bGoverno\b"],
}

_REF_PATTERNS = [
    re.compile(r"Regulamento\s*\((?:UE|CE)\)\s*(?:n\.?\s*º\s*)?\d{3,4}/\d{2,4}", re.I),
    re.compile(r"Regulation\s*\((?:EU|EC)\)\s*(?:No\.?\s*)?\d{3,4}/\d{2,4}", re.I),
    re.compile(r"Diretiva\s*\((?:UE|CE)\)\s*\d{4}/\d+", re.I),
    re.compile(r"Directive\s*\((?:EU|EC)\)\s*\d{4}/\d+", re.I),
    re.compile(r"\bCOM\s*\(\d{4}\)\s*\d+"),
    re.compile(r"\bBoR\s*\(\d{2}\)\s*\d+"),
    re.compile(r"\bECC\s+(?:Decision|Report|Recommendation)\s*\(\d{2}\)\s*\d+", re.I),
    re.compile(r"\bCEPT\s+Report\s+\d+", re.I),
    re.compile(r"\bRSPG\s*\d{2}-\d{3}"),
]

_COMPILED = {name: [re.compile(p) for p in pats] for name, pats in _ENTITY_PATTERNS.items()}


def find_entities(text: str) -> list[str]:
    if not text:
        return []
    found: list[str] = []
    for name, pats in _COMPILED.items():
        if any(p.search(text) for p in pats):
            found.append(name)
    for p in _REF_PATTERNS:
        for m in p.finditer(text):
            ref = re.sub(r"\s+", " ", m.group(0)).strip()
            if ref not in found:
                found.append(ref)
    return found
