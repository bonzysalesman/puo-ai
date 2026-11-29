"""Clean OCR noise from Sesotho headwords and terms.

Only fixes that cannot change a real word are applied automatically:
  * stray punctuation at either end ("poone." -> "poone", ".e otileng" -> "e otileng");
    a leading apostrophe is kept because it is orthography ('me, ’mutla)
  * runs of spaces collapsed
  * "tS", "t8", "t3", "t§", "t¥", "t&8" -> "tš": OCR misreads of š (tSimo -> tšimo);
    none of these sequences occurs in Sesotho orthography
  * digit misreads of the French-style letters these sources use: "6" next to a
    letter -> "ô" (bohl6k6 -> bohlôkô), "0" inside a word -> "o", "1" before a
    vowel/ô at a word start -> "l" (1é -> lé), and stray list numbers at either
    end ("1 setšelo", "nako. 1"); a lone "6" and real numbers (tse 1760, 2/) are kept

Anything else that looks wrong (other digits, stray symbols, capitals inside a
word, embedded line breaks) is only flagged by `review_flags` for a person to fix.
"""
import re
from typing import List

_EDGE_TRAIL = re.compile(r"[\s.,;:]+$")
_EDGE_LEAD = re.compile(r"^[\s.,;:\-—–]+")
_SPACES = re.compile(r"[ \t]{2,}")
_SH = re.compile(r"(?<=t)(?:&8|[S8§¥3])(?=[a-zôêéèëöü])")

# Digit misreads. Casalis, Mabille and Paroz wrote Sesotho with French
# letterforms (é, ô, ...); OCR engines read the ô as "6". Restoring the French
# glyph is the fix, not guessing the modern spelling.
_LETTER = "a-zA-Zôêéèëöüš"
_O_CIRC = re.compile(rf"(?<=[{_LETTER}\-])6|6(?=[{_LETTER}])")          # bohl6k6 -> bohlôkô
_ZERO = re.compile(rf"(?<=[{_LETTER}])0(?=[{_LETTER}]|\b|$)")          # utl0isisa -> utloisisa
_ONE_L = re.compile(r"(?<![\w])1(?=[aeiouéèêô6])")                       # 1é -> lé, 16ki -> lôki
_LEAD_NUM = re.compile(rf"^(?:\d{{2,}}\.?|[0-57-9]\.?|\d\.)\s+(?=[{_LETTER}])")  # "1 setšelo"; lone "6" kept
_TRAIL_NUM = re.compile(r"(?<=\.)\s*\d+\.?$")                             # "nako. 1"


def fix_digit_misreads(text: str) -> str:
    out = _LEAD_NUM.sub("", text)
    out = _TRAIL_NUM.sub("", out)
    out = _ONE_L.sub("l", out)
    for _ in range(2):  # adjacent misreads ("66") need a second pass
        out = _O_CIRC.sub("ô", out)
        out = _ZERO.sub("o", out)
    return out


def clean_sesotho(text: str) -> str:
    if not isinstance(text, str):
        return text
    out = fix_digit_misreads(text)
    out = _EDGE_TRAIL.sub("", out)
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
