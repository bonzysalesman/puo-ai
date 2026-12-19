"""Phase 0 data repairs for the split datasets.

Brings the committed data in line with its own schemas, without guessing:

* Headword forms: drop ``tone_marked``, ``ipa`` and ``tone_pattern`` when they
  are empty strings. A blank value is absence, not data.
* Attestations missing ``method``: label them ``legacy_manual_unrecorded``
  (the producing step was never recorded) and derive ``match_terms`` from the
  sense's Sesotho terms that actually occur in the corpus text.
* Corpus rows missing the ``ref`` key: move to ``data/corpus.quarantine.json``
  when nothing links to them, otherwise add an empty ``ref``.
* Empty corpus ``ref``: fill the verse code (``v`` + book + chapter:03 +
  verse:03, the format the rest of the corpus uses) only when the source names
  a mappable book, chapter and verse. Everything else is left for Phase 1.

Safe to run repeatedly: a second run changes nothing.
"""

import argparse
import json
import re
from typing import Dict, List, Optional, Tuple

FORM_OPTIONAL_FIELDS = ("tone_marked", "ipa", "tone_pattern")
LEGACY_METHOD = "legacy_manual_unrecorded"

# Canonical book numbers (Genesis = 1 ... Revelation = 66), only for the
# spellings that occur in corpus sources today. Extend as sources grow.
BOOK_NUMBERS = {
    "gen": 1, "genesis": 1,
    "exodus": 2, "ex": 2,
    "psalm": 19, "psalms": 19, "ps": 19,
    "romans": 45, "rom": 45,
}

_REF_PATTERNS = (
    # "JW Bible - Gen2 (2:7)"
    re.compile(r"-\s*([A-Za-z]+)\s*\d+\s*\((\d+):(\d+)\)\s*$"),
    # "JW Bible - Psalm 103:12", "NKJV - Romans 13:7"
    re.compile(r"-\s*([A-Za-z]+)\s+(\d+):(\d+)\s*$"),
)


def drop_empty_form_fields(lexicon: List[Dict]) -> int:
    """Remove empty optional fields from every headword form. Returns count removed."""
    removed = 0
    for entry in lexicon:
        for form in entry.get("headword_sesotho", []) or []:
            if not isinstance(form, dict):
                continue
            for key in FORM_OPTIONAL_FIELDS:
                if key in form and not str(form[key]).strip():
                    del form[key]
                    removed += 1
    return removed


def verse_code_from_source(source: str) -> Optional[str]:
    for pattern in _REF_PATTERNS:
        m = pattern.search(source or "")
        if not m:
            continue
        book = BOOK_NUMBERS.get(m.group(1).lower())
        if book is None:
            return None
        return f"v{book}{int(m.group(2)):03d}{int(m.group(3)):03d}"
    return None


def backfill_attestations(lexicon: List[Dict], corpus: List[Dict], attestations: List[Dict]) -> int:
    terms_by_sense = {
        s["sense_id"]: [t for t in s.get("sesotho_term", []) if isinstance(t, str) and t.strip()]
        for e in lexicon for s in e.get("senses", [])
    }
    text_by_corpus = {c["corpus_id"]: str(c.get("sesotho_text", "")).lower() for c in corpus}
    fixed = 0
    for row in attestations:
        if row.get("method"):
            continue
        text = text_by_corpus.get(row.get("corpus_id"), "")
        row["method"] = LEGACY_METHOD
        if "match_terms" not in row:
            row["match_terms"] = [t for t in terms_by_sense.get(row.get("sense_id"), []) if t.lower() in text]
        fixed += 1
    return fixed


def repair_corpus(corpus: List[Dict], attestations: List[Dict]) -> Tuple[List[Dict], List[Dict], int]:
    linked = {a.get("corpus_id") for a in attestations}
    kept, quarantined, refs_filled = [], [], 0
    for row in corpus:
        if "ref" not in row:
            if row["corpus_id"] not in linked:
                quarantined.append(dict(row, quarantine_reason="missing_ref_unlinked"))
                continue
            row["ref"] = ""
        if not row["ref"]:
            code = verse_code_from_source(row.get("source", ""))
            if code:
                row["ref"] = code
                refs_filled += 1
        kept.append(row)
    return kept, quarantined, refs_filled


def _load(path: str, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def _dump(obj, path: str):
    # Keep each file's existing final-newline convention so diffs stay minimal.
    try:
        with open(path, "rb") as f:
            f.seek(-1, 2)
            trailing = f.read(1) == b"\n"
    except (FileNotFoundError, OSError):
        trailing = True
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        if trailing:
            f.write("\n")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--data-dir", default="data")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    d = a.data_dir
    lexicon = _load(f"{d}/lexicon.json")
    corpus = _load(f"{d}/corpus.json")
    attestations = _load(f"{d}/attestations.json")
    corpus_q = _load(f"{d}/corpus.quarantine.json", [])

    forms = drop_empty_form_fields(lexicon)
    atts = backfill_attestations(lexicon, corpus, attestations)
    corpus, newly_q, refs = repair_corpus(corpus, attestations)

    print(f"Empty form fields removed: {forms}")
    print(f"Attestations labelled {LEGACY_METHOD}: {atts}")
    print(f"Corpus rows quarantined: {len(newly_q)}")
    print(f"Corpus refs filled from source: {refs}")
    if a.dry_run:
        print("Dry run: nothing written.")
        return
    _dump(lexicon, f"{d}/lexicon.json")
    _dump(corpus, f"{d}/corpus.json")
    _dump(attestations, f"{d}/attestations.json")
    if newly_q:
        _dump(corpus_q + newly_q, f"{d}/corpus.quarantine.json")


if __name__ == "__main__":
    main()
