"""Clean OCR noise from Sesotho headwords and terms.

Only fixes that cannot change a real word are applied automatically:
  * stray punctuation at either end ("poone." -> "poone", ".e otileng" -> "e otileng");
    a leading apostrophe is kept because it is orthography ('me, ’mutla)
  * runs of spaces collapsed
  * "tS" and "t8" -> "tš": OCR misreads of š (tSimo -> tšimo, t8ehali -> tšehali);
    neither sequence occurs in Sesotho orthography

Anything else that looks wrong (other digits, stray symbols, capitals inside a
word, embedded line breaks) is only flagged by `review_flags` for a person to fix.
"""
import re
from typing import List

_EDGE_TRAIL = re.compile(r"[\s.,;:]+$")
_EDGE_LEAD = re.compile(r"^[\s.,;:\-—–]+")
_SPACES = re.compile(r"[ \t]{2,}")
_SH = re.compile(r"(?<=t)[S8](?=[a-zôêéèëöü])")


def clean_sesotho(text: str) -> str:
    if not isinstance(text, str):
        return text
    out = _EDGE_TRAIL.sub("", text)
    out = _EDGE_LEAD.sub("", out)
    out = _SPACES.sub(" ", out)
    out = _SH.sub("š", out)
    return out.strip()


_FLAGS = [
    ("digit", re.compile(r"\d")),
    # "/" is left out: it separates variants (setopo / litopo)
    ("symbol", re.compile(r"[\^&@#$%*_=+<>|\\~{}\[\]]")),
    ("capital_inside_word", re.compile(r"[a-zôêéèëöüš][A-Z]")),
    ("line_break", re.compile(r"\n")),
]


def review_flags(text: str) -> List[str]:
    """Reasons a (cleaned) value still needs a human look; empty if none."""
    if not isinstance(text, str):
        return []
    flags = [name for name, pat in _FLAGS if pat.search(text)]
    # Balanced "(note)" is an inline gloss; only a lone bracket suggests OCR loss.
    if text.count("(") != text.count(")"):
        flags.append("unbalanced_parenthesis")
    return flags
