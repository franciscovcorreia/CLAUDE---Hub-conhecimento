"""Normalização de texto, deteção de língua e radicalização (stemming) local."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from functools import lru_cache

import snowballstemmer

_WS = re.compile(r"[ \t  -​ 　]+")
_MULTI_NL = re.compile(r"\n{3,}")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
WORD_RE = re.compile(r"\w+", re.UNICODE)


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def fold(s: str) -> str:
    """Minúsculas, sem acentos e com espaços normalizados (para comparação)."""
    return re.sub(r"\s+", " ", strip_accents(s or "").casefold()).strip()


def name_key(s: str) -> str:
    """Chave de comparação de nomes: sem acentos, minúsculas, sem pontuação."""
    s = fold(s).replace("_", " ")
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def clean_text(s: str | None) -> str:
    if not s:
        return ""
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = _CTRL.sub(" ", s)
    lines = [_WS.sub(" ", ln).strip() for ln in s.split("\n")]
    s = "\n".join(lines)
    return _MULTI_NL.sub("\n\n", s).strip()


def text_hash(s: str) -> str:
    return hashlib.sha1(fold(s).encode("utf-8")).hexdigest()


def word_count(s: str) -> int:
    return len(WORD_RE.findall(s or ""))


_STOP_PT = set("""a o os as de da do das dos e em no na nos nas um uma para por com que se não ao aos à às é são ser foi como mais pela pelo pelas pelos sobre também entre este esta estes estas isso essa esse ou já quando onde muito sua seu suas seus deve devem""".split())
_STOP_EN = set("""the of and to in is are for on with that this be by as an at from or it which not have has was were will should can may their its these those such into also""".split())


def detect_language(text: str) -> str:
    toks = WORD_RE.findall((text or "")[:20000].casefold())
    if len(toks) < 5:
        return ""
    pt = sum(1 for t in toks if t in _STOP_PT)
    en = sum(1 for t in toks if t in _STOP_EN)
    if pt == en == 0:
        return ""
    return "pt" if pt >= en else "en"


_PT = snowballstemmer.stemmer("portuguese")
_EN = snowballstemmer.stemmer("english")


@lru_cache(maxsize=200_000)
def stems_for(token: str) -> tuple[str, ...]:
    """Radicais em português e inglês de um termo (já em minúsculas)."""
    a = strip_accents(_PT.stemWord(token))
    b = strip_accents(_EN.stemWord(token))
    return (a,) if a == b else (a, b)


def stem_field(text: str) -> str:
    out: list[str] = []
    for tok in WORD_RE.findall((text or "").casefold()):
        if tok.isdigit() or len(tok) < 3:
            continue
        out.extend(stems_for(tok))
    return " ".join(out)


STOPWORDS = _STOP_PT | _STOP_EN
