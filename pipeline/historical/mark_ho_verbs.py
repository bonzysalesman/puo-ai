"""Mark Sesotho headwords that start with "ho" as verbs.

"ho" means "to", so "ho hlalefa" is a verb whatever the English headword is
(rule given by a Sesotho reader, 20 Dec 2026). Casalis prints the part of
speech of the English word, so "Civilization, n., ho hlalefa" had been stored
as a noun. The printed label stays in `source_tag`, and the part of speech the
entry had for its English headword is kept in `english_pos`.

The page loaders call mark() too, so a re-run does not undo this and new
entries come in as verbs.

Usage:
  python pipeline/historical/mark_ho_verbs.py [--dry-run]
"""
import argparse
import json
import re
from pathlib import Path

LEXICON = Path(__file__).resolve().parents[2] / "data/lexicon.json"
_HO = re.compile(r"^h[oōŏ]\s+\S", re.I)


def mark(entry):
    """Mark one entry in place; return True if it changed."""
    forms = entry.get("headword_sesotho") or [{}]
    tags = [p["tag"] for p in entry["pos"]]
    if not _HO.match(forms[0].get("orthographic", "")) or not tags or "verb" in tags:
        return False
    first = entry["pos"][0]
    item = {"tag": "verb", "full": "Verb"}
    if first.get("source_tag"):
        item["source_tag"] = first["source_tag"]
    entry["pos"] = [item]
    if entry.get("headword_english") and first["tag"] != "unknown":
        entry["english_pos"] = first["tag"]
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    lexicon = json.loads(LEXICON.read_text(encoding="utf-8"))
    changed = [e["entry_id"] for e in lexicon if mark(e)]
    print(f"Entries marked as verbs: {len(changed)}")
    if changed and not a.dry_run:
        LEXICON.write_text(json.dumps(lexicon, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
