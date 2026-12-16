#!/usr/bin/env python3
"""Repair lexicon entries that do not conform to schemas/lexicon.schema.json.

The historical dictionary integration produced a handful of shapes that the
schema rejects:

* ``pos`` items were written as bare strings (``"noun"``) instead of
  ``{"tag": ..., "full": ...}`` objects.
* ``syllables`` items were written as ``{"orthographic": ...}`` dicts or as
  integers instead of strings.
* ``headword_sesotho`` objects were missing ``ipa`` / ``tone_pattern``.
* ``morphology`` objects were missing ``root`` / ``derivation`` / ``noun_class``.

This module normalises those shapes in place and is idempotent, so it is safe to
run more than once. Existing values are preserved whenever possible.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

POS_LABELS = {
    "noun": "Noun",
    "verb": "Verb",
    "adjective": "Adjective",
    "adverb": "Adverb",
    "pronoun": "Pronoun",
    "preposition": "Preposition",
    "conjunction": "Conjunction",
    "interjection": "Interjection",
    "particle": "Particle",
    "prefix": "Prefix",
    "unknown": "Unknown",
}

POS_ALIASES = {
    "n": "noun",
    "n.": "noun",
    "v": "verb",
    "v.": "verb",
    "adj": "adjective",
    "adj.": "adjective",
    "a": "adjective",
    "a.": "adjective",
    "adv": "adverb",
    "adv.": "adverb",
    "pron": "pronoun",
    "pron.": "pronoun",
    "prep": "preposition",
    "prep.": "preposition",
    "conj": "conjunction",
    "conj.": "conjunction",
    "interj": "interjection",
    "interj.": "interjection",
    "part": "particle",
    "part.": "particle",
    "pref": "prefix",
    "pref.": "prefix",
}


def _text(value: Any) -> str:
    """Return a string representation suitable for a string schema field."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return str(value)


PLACEHOLDER_VALUES = {"none", "null", "nan", "nil", "n/a"}


def is_placeholder(value: Any) -> bool:
    """True for a string that only represents a missing value."""
    return isinstance(value, str) and value.strip().lower() in PLACEHOLDER_VALUES


def normalise_pos_item(item: Any) -> Dict[str, Any]:
    """Normalise a single ``pos`` item to the schema's object shape."""
    if isinstance(item, dict):
        result = dict(item)
        tag = _text(result.get("tag")).strip().lower()
        tag = POS_ALIASES.get(tag, tag)
        if tag not in POS_LABELS:
            tag = "unknown"
        result["tag"] = tag
        result["full"] = _text(result.get("full")).strip() or POS_LABELS[tag]
        return result

    raw = _text(item).strip()
    key = raw.lower().rstrip(".")
    tag = POS_ALIASES.get(raw.lower(), POS_ALIASES.get(key, key))
    if tag not in POS_LABELS:
        tag = "unknown"
    result: Dict[str, Any] = {"tag": tag, "full": POS_LABELS[tag]}
    if raw and raw.lower() not in (tag, POS_LABELS[tag].lower()):
        result["source_tag"] = raw
    return result


def normalise_syllables(items: Iterable[Any], headword: str) -> List[str]:
    """Flatten syllable records to the plain strings the schema expects."""
    result: List[str] = []
    for item in items or []:
        if isinstance(item, str):
            text = item
        elif isinstance(item, dict):
            text = _text(item.get("orthographic") or item.get("syllable") or item.get("text"))
        elif isinstance(item, (int, float)):
            # A bare number carries no orthography; fall back to the headword.
            text = headword
        else:
            text = _text(item)
        if text:
            result.append(text)
    if not result and headword:
        result.append(headword)
    return result


def normalise_headword(headword: Any) -> Dict[str, Any]:
    """Ensure a ``headword_sesotho`` item has all required string fields."""
    if isinstance(headword, str):
        result: Dict[str, Any] = {"orthographic": headword}
    elif isinstance(headword, dict):
        result = dict(headword)
    else:
        result = {"orthographic": _text(headword)}

    for field in ("orthographic", "tone_marked", "ipa", "tone_pattern"):
        result[field] = _text(result.get(field))
    return result


def normalise_morphology(morphology: Any, headword: str) -> Dict[str, Any]:
    """Ensure a ``morphology`` object has the required string fields."""
    result = dict(morphology) if isinstance(morphology, dict) else {}
    for key, value in list(result.items()):
        if is_placeholder(value):
            # A stringified ``None`` from an earlier export is not a value.
            result[key] = ""
        elif not isinstance(value, (dict, list, bool)) and value is not None:
            result[key] = _text(value)

    if not result.get("root"):
        result["root"] = headword
    if not result.get("derivation"):
        result["derivation"] = result.get("source") or "Historical Entry"
    if not result.get("noun_class"):
        result["noun_class"] = "unknown"
    return result


def normalise_entry(entry: Dict[str, Any]) -> bool:
    """Normalise one entry in place. Return True when anything changed."""
    before = json.dumps(entry, sort_keys=True, ensure_ascii=False)

    if is_placeholder(entry.get("headword_english")):
        entry["headword_english"] = ""

    pos = entry.get("pos")
    if not isinstance(pos, list):
        pos = [pos] if pos is not None else []
    entry["pos"] = [normalise_pos_item(item) for item in pos]

    headwords = entry.get("headword_sesotho")
    if not isinstance(headwords, list):
        headwords = [headwords] if headwords is not None else []
    headwords = [normalise_headword(item) for item in headwords]
    entry["headword_sesotho"] = headwords
    primary = headwords[0]["orthographic"] if headwords else _text(entry.get("headword_english"))

    entry["syllables"] = normalise_syllables(entry.get("syllables"), primary)
    entry["morphology"] = normalise_morphology(entry.get("morphology"), primary)

    after = json.dumps(entry, sort_keys=True, ensure_ascii=False)
    return before != after


def repair_lexicon(path: Path, write: bool = False) -> int:
    """Repair every entry in the lexicon. Returns the number of changed entries."""
    with path.open(encoding="utf-8") as handle:
        lexicon = json.load(handle)

    changed = sum(1 for entry in lexicon if normalise_entry(entry))

    if write and changed:
        with path.open("w", encoding="utf-8") as handle:
            json.dump(lexicon, handle, ensure_ascii=False, indent=2)
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lexicon", default="data/lexicon.json", type=Path)
    parser.add_argument("--write", action="store_true", help="Write the repaired lexicon")
    args = parser.parse_args()

    changed = repair_lexicon(args.lexicon, write=args.write)
    action = "Repaired" if args.write else "Would repair"
    print(f"{action} {changed} entries in {args.lexicon}")


if __name__ == "__main__":
    main()
