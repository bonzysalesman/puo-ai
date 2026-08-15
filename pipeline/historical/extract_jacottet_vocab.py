#!/usr/bin/env python3
"""
extract_jacottet_vocab.py
Extract the main vocabulary from Jacottet (1906) "A Practical Method to Learn Sesuto".

Page mapping:  book_page = pdf_page - PDF_OFFSET   (PDF_OFFSET = 17)
Noun/adj/adv:  PDF pp. 215-227  (book pp. 198-210)
Verbs:         PDF pp. 228-244  (book pp. 211-227)

Outputs:
  historical/jacottet/jacottet_nouns_raw.json
  historical/jacottet/jacottet_verbs_raw.json

Run from the project root:
  /usr/bin/python3 pipeline/historical/extract_jacottet_vocab.py
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Optional, Tuple, List

import fitz  # PyMuPDF (/usr/bin/python3 has 1.26.5)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PDF_OFFSET = 17  # correct offset confirmed from book/PDF page cross-check

NOUN_PAGES = list(range(215, 228))  # PDF pp. 215-227 inclusive
VERB_PAGES = list(range(228, 245))  # PDF pp. 228-244 inclusive

SPLIT_X  = 158   # x < SPLIT_X  → left column;  x >= SPLIT_X → right column
L_MARGIN = 40    # x ≤ L_MARGIN → left-column entry start (vs continuation)
R_MARGIN = 172   # x ≤ R_MARGIN → right-column entry start
ROW_TOL  = 5     # pixels: words within ROW_TOL of each other share a row

SOURCE_TAG = "jacottet_1906"

# ---------------------------------------------------------------------------
# Abbreviation key — book pp. 196-197
# ---------------------------------------------------------------------------

ABBREV = {
    "adj.":       "adjective",
    "adv.":       "adverb",
    "conj.":      "conjunction",
    "fem.":       "feminine",
    "for.":       "foreign",
    "int.":       "interjection",
    "loc.":       "locative",
    "pl.":        "plural",
    "prep.":      "preposition",
    "sing.":      "singular",
    "verb conj.": "verbal_conjunction",
    "verb part.": "verbal_particle",
    # verb
    "t.":         "transitive",
    "tt.":        "doubly_transitive",
    "n.":         "neuter",
    "pass.":      "passive",
    "aux.":       "auxiliary",
    "caus.":      "causative",
    "dir.":       "directive",
    "stat.":      "stative",
    "rec.":       "reciprocal",
    "inv.":       "inversive",
    "aug.":       "augmentative",
    "ref.":       "reflexive",
}

SPECIES_KEYS = frozenset(
    ["caus.", "dir.", "int.", "stat.", "rec.", "inv.", "aug.", "ref.", "pass.", "aux."]
)

# ---------------------------------------------------------------------------
# OCR normalisation
# ---------------------------------------------------------------------------

_OCR_RULES = [
    (re.compile(r'\(\s*(\d)\s*\)'),         r'(\1)'),       # ( 1 ) → (1)
    (re.compile(r'\s+\.'),                   '.'),           # word . → word.
    (re.compile(r'\s+,'),                    ','),           # word , → word,
    (re.compile(r'\s+;'),                    ';'),           # word ; → word;
    (re.compile(r',\s*\.'),                  '.'),           # ,. → .
    (re.compile(r'\.{2,}'),                  '.'),           # .. → .
    (re.compile(r'\b-dj\.'),                 'adj.'),        # -dj. → adj.
    (re.compile(r'\badj[,\.]\s*\.'),         'adj.'),        # adj,. → adj.
    (re.compile(r'\badj,\b'),                'adj.'),        # adj, → adj.
    (re.compile(r'\badj\s+\.'),              'adj.'),
    (re.compile(r'\bfor\s+\.,'),             'for.,'),       # for ., → for.,
    (re.compile(r'[>*]'),                    ''),            # stray OCR glyphs
    (re.compile(r'([a-z])-\s+([a-z])'),     r'\1\2'),       # hyphenated wrap
    (re.compile(r'\s{2,}'),                  ' '),           # multiple spaces
]

_SKIP_LINE = re.compile(
    r'^\s*(\d{1,3}|[12]\s*[.\-—]|Nouns|NOUNS|Verbs|VERBS'
    r'|ADJECTIVES|ADVERBS|ETC|ADJ|ADV)\s*$',
    re.IGNORECASE,
)


def normalize(text: str) -> str:
    for pattern, replacement in _OCR_RULES:
        text = pattern.sub(replacement, text)
    return text.strip()


# ---------------------------------------------------------------------------
# Two-column reconstruction
# ---------------------------------------------------------------------------

def _words_to_entries(col_words: list, margin: int) -> list[str]:
    """
    Group words into visual rows, then merge indented rows as continuations
    of the previous entry.  Returns a list of assembled entry strings.

    Row grouping uses a running y-window rather than fixed buckets: any word
    whose y0 falls within ROW_WINDOW pixels of the current row's minimum y0
    is added to that row.  This handles the 1906 typeset's 1-6px baseline
    variation within a single line without merging adjacent lines.
    """
    ROW_WINDOW = 9   # pixels: same row if within this band of current row min_y

    # Sort by y0 ascending, then x0
    col_sorted = sorted(col_words, key=lambda w: (w[1], w[0]))

    rows: list[list[tuple]] = []   # each row is [(x0, text), ...]
    cur_row: list[tuple] = []
    cur_min_y: float = -1.0

    for x0, y0, x1, y1, text, *_ in col_sorted:
        if cur_min_y < 0 or y0 - cur_min_y > ROW_WINDOW:
            if cur_row:
                rows.append(cur_row)
            cur_row = [(x0, text)]
            cur_min_y = y0
        else:
            cur_row.append((x0, text))

    if cur_row:
        rows.append(cur_row)

    # Merge rows into entries (indented row = continuation of previous entry)
    entries: list[str] = []
    fragments: list[str] = []
    for row in rows:
        min_x = min(x for x, _ in row)
        row_text = " ".join(t for _, t in sorted(row, key=lambda p: p[0])).strip()
        if not row_text or _SKIP_LINE.match(row_text):
            continue
        if min_x <= margin or not fragments:
            if fragments:
                entries.append(" ".join(fragments))
            fragments = [row_text]
        else:
            fragments.append(row_text)
    if fragments:
        entries.append(" ".join(fragments))
    return entries


def extract_column_entries(page) -> Tuple[List[str], List[str]]:
    """Return (left_raw_entries, right_raw_entries) for one vocabulary page."""
    words = page.get_text("words")
    left_words = sorted(
        [w for w in words if w[2] <= SPLIT_X],
        key=lambda w: (round(w[1] / ROW_TOL) * ROW_TOL, w[0]),
    )
    right_words = sorted(
        [w for w in words if w[0] >= SPLIT_X],
        key=lambda w: (round(w[1] / ROW_TOL) * ROW_TOL, w[0]),
    )
    return _words_to_entries(left_words, L_MARGIN), _words_to_entries(right_words, R_MARGIN)


# ---------------------------------------------------------------------------
# Noun / adjective / adverb parser
# ---------------------------------------------------------------------------

_FEMININE_RE  = re.compile(r'\(fem\.\s*([^)]+)\)')
_FOREIGN_RE   = re.compile(r'\bfor\.\s*,?\s*')
_PLUR_ONLY_RE = re.compile(r'\bplur\.\b')
_CROSS_REF_RE = re.compile(r'\(?see\s+L[\s.]*\d+[^)]*\)?', re.IGNORECASE)
_ADJ_POS_RE   = re.compile(r'\badj\.\s*,')

# General noun pattern: headword (N) [plural,] [for.,] gloss
_NOUN_RE = re.compile(
    r'^([—\-]?[a-zšôàèéûîŠ\'\'][a-zšôàèéûîŠ\'\'\-]*)\s*'  # headword
    r'(?:\((\d)\)\s*)?'                                     # (class)
    r'(?:([a-z][a-zšôàèéûîŠ\'\'\-]+),\s*)?'                # plural
    r'(?:plur\.\s*,?\s*)?'                                  # plur. marker
    r'(.+)$',
    re.DOTALL,
)

# Non-noun POS: adv., prep., conj., int., verb conj., verb part.
_GRAMMAR_WORD_RE = re.compile(
    r'^([a-z][a-zšôàèéûî\'\' \-]+?)\s*,\s*'
    r'(adv\.|prep\.|conj\.|int\.|verb conj\.|verb part\.)\s*,?\s*'
    r'(.+)$',
    re.IGNORECASE | re.DOTALL,
)


def parse_noun_entry(raw: str, source_page: int) -> dict:
    text = normalize(raw)
    result = {
        "headword":    "",
        "class":       None,
        "plural":      None,
        "plural_only": False,
        "pos":         "noun",
        "english":     "",
        "feminine":    None,
        "loanword":    False,
        "cross_refs":  [],
        "source_page": source_page,
        "source":      SOURCE_TAG,
        "_raw":        raw,
        "_parse_ok":   False,
    }
    if not text:
        return result

    # Cross-references
    result["cross_refs"] = [m.strip() for m in _CROSS_REF_RE.findall(text)]
    text = _CROSS_REF_RE.sub("", text).strip()

    # Feminine form
    fm = _FEMININE_RE.search(text)
    if fm:
        result["feminine"] = fm.group(1).strip()
        text = _FEMININE_RE.sub("", text).strip()

    # Loanword
    if _FOREIGN_RE.search(text):
        result["loanword"] = True
        text = _FOREIGN_RE.sub("", text).strip()

    # Plural-only
    if _PLUR_ONLY_RE.search(text):
        result["plural_only"] = True

    # Adjective root (starts with — or -)
    if text.startswith("—") or (text.startswith("-") and not text.startswith("-beli")):
        result["pos"] = "adjective"
        comma = text.find(",")
        if comma > 0:
            result["headword"] = text[1:comma].strip()
            result["english"]  = text[comma + 1:].strip()
        else:
            result["headword"] = text[1:].strip()
        result["_parse_ok"] = True
        return result

    # Grammatical word (adv., prep., conj., int.)
    gm = _GRAMMAR_WORD_RE.match(text)
    if gm:
        result["headword"] = gm.group(1).strip()
        result["pos"]      = ABBREV.get(gm.group(2).strip(), gm.group(2).strip())
        result["english"]  = gm.group(3).strip()
        result["_parse_ok"] = True
        return result

    # General noun
    nm = _NOUN_RE.match(text)
    if nm:
        hw, cls, plural, gloss = nm.groups()
        result["headword"] = hw.strip().rstrip(",").strip()
        result["class"]    = int(cls) if cls else None
        result["plural"]   = plural.strip().rstrip(",").strip() if plural else None
        gloss = (gloss or "").strip().lstrip(",").strip()
        if _ADJ_POS_RE.search(gloss):
            result["pos"] = "noun/adjective"
        result["english"]  = gloss
        result["_parse_ok"] = True
        return result

    # Fallback
    result["headword"]  = text.split()[0].strip(",") if text else ""
    result["english"]   = text
    result["_parse_ok"] = False
    return result


# ---------------------------------------------------------------------------
# Verb parser
# ---------------------------------------------------------------------------

# Stem (perfect), transitivity, [species,] gloss
_VERB_RE = re.compile(
    r'^([a-zšôàèéûî\'\-]+)'      # verb stem (no 'ho' prefix)
    r'(?:\s*\(([^)]+)\))?'        # (perfect)
    r'\s*,?\s*'
    r'(t{1,2}\.|n\.)?'            # transitivity
    r'\s*,?\s*'
    r'(.+)?$',
    re.DOTALL,
)

_SPECIES_LEAD_RE = re.compile(
    r'^\s*(caus\.|dir\.|int\.|stat\.|rec\.|inv\.|aug\.|ref\.|pass\.|aux\.)\s*,?\s*'
)

_SEE_RE = re.compile(r'^([a-z][a-z\'\-]+)[,\s]+see\s+(.+)$', re.IGNORECASE)


def parse_verb_entry(raw: str, source_page: int) -> dict:
    text = normalize(raw)
    result = {
        "stem":        "",
        "perfect":     None,
        "transitivity": None,
        "species":     [],
        "english":     "",
        "cross_ref":   None,
        "source_page": source_page,
        "source":      SOURCE_TAG,
        "_raw":        raw,
        "_parse_ok":   False,
    }
    if not text:
        return result

    # Cross-reference only: "biletsa, see bitsa"
    sm = _SEE_RE.match(text)
    if sm:
        result["stem"]      = sm.group(1)
        result["cross_ref"] = sm.group(2).strip()
        result["_parse_ok"] = True
        return result

    vm = _VERB_RE.match(text)
    if not vm:
        result["stem"] = text.split()[0].strip(",") if text else ""
        return result

    stem, perfect, trans, rest = vm.groups()
    result["stem"]   = stem.strip()
    result["perfect"] = perfect.strip() if perfect else None
    if trans:
        result["transitivity"] = ABBREV.get(trans.strip(), trans.strip())

    if rest:
        rest = rest.strip().lstrip(",").strip()
        species = []
        while True:
            sm2 = _SPECIES_LEAD_RE.match(rest)
            if sm2:
                species.append(ABBREV.get(sm2.group(1), sm2.group(1)))
                rest = rest[sm2.end():].strip()
            else:
                break
        result["species"] = species
        result["english"] = rest.strip()

    result["_parse_ok"] = True
    return result


# ---------------------------------------------------------------------------
# Page processing
# ---------------------------------------------------------------------------

def process_pages(doc, pdf_pages: List[int], parser_fn, label: str) -> List[dict]:
    all_entries: list[dict] = []
    flagged = 0
    for pdf_page_num in pdf_pages:
        page = doc[pdf_page_num - 1]  # fitz is 0-indexed
        book_page = pdf_page_num - PDF_OFFSET
        left, right = extract_column_entries(page)
        for raw in left + right:
            entry = parser_fn(raw, book_page)
            if entry:
                if not entry.get("_parse_ok"):
                    flagged += 1
                all_entries.append(entry)
    print(f"  {label}: {len(all_entries)} entries, {flagged} flagged for review")
    return all_entries


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--pdf",
        default="sources/new_ingest/Edouard_Jacottet_A_Practical_Method_to_Learn_Sesuto.pdf",
    )
    ap.add_argument("--out-dir", default="historical/jacottet")
    args = ap.parse_args()

    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        print(f"ERROR: PDF not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(str(pdf_path))
    print(f"Opened: {pdf_path.name}  ({doc.page_count} PDF pages)")

    print("Extracting noun/adjective/adverb vocabulary (PDF pp. 215-227)...")
    noun_entries = process_pages(doc, NOUN_PAGES, parse_noun_entry, "Noun/Adj/Adv")

    print("Extracting verb vocabulary (PDF pp. 228-244)...")
    verb_entries = process_pages(doc, VERB_PAGES, parse_verb_entry, "Verbs")

    noun_out = out_dir / "jacottet_nouns_raw.json"
    verb_out  = out_dir / "jacottet_verbs_raw.json"

    with open(noun_out, "w", encoding="utf-8") as f:
        json.dump(noun_entries, f, indent=2, ensure_ascii=False)
    with open(verb_out, "w", encoding="utf-8") as f:
        json.dump(verb_entries, f, indent=2, ensure_ascii=False)

    print(f"\nWritten: {noun_out}  ({len(noun_entries)} entries)")
    print(f"Written: {verb_out}   ({len(verb_entries)} entries)")
    total = len(noun_entries) + len(verb_entries)
    total_flagged = sum(1 for e in noun_entries + verb_entries if not e.get("_parse_ok"))
    print(f"Total:   {total} entries  ({total_flagged} flagged, {total - total_flagged} clean)")


if __name__ == "__main__":
    main()
