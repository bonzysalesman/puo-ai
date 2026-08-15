#!/usr/bin/env python3
"""
Migrate POS fields from string format to schema-compliant dict format.

Fixes two mechanical issues from the bulk conversation-extraction injection:

1. pos_string_format: ["noun"] → [{"tag": "noun", "full": "Noun"}]
2. duplicate_sense_ids: appends _b, _c, etc. to duplicates within an entry

Usage:
    python3 pipeline/historical/migrate_pos_format.py --dry-run   # preview counts
    python3 pipeline/historical/migrate_pos_format.py             # apply in-place
    python3 pipeline/historical/migrate_pos_format.py --fix-dupes # also fix duplicate sense_ids
"""

import json
import shutil
import argparse
from pathlib import Path
from datetime import datetime

LEXICON = Path(__file__).parent.parent.parent / "data" / "lexicon.json"
BACKUPS = Path(__file__).parent.parent.parent / "backups"

POS_FULL_NAMES = {
    "noun": "Noun",
    "verb": "Verb",
    "adjective": "Adjective",
    "adverb": "Adverb",
    "pronoun": "Pronoun",
    "preposition": "Preposition",
    "conjunction": "Conjunction",
    "interjection": "Interjection",
    "particle": "Particle",
    "copulative": "Copulative",
    "ideophone": "Ideophone",
    "locative": "Locative",
    "relative": "Relative",
    "numeral": "Numeral",
}


def normalise_pos_tag(tag: str) -> dict:
    tag = tag.strip().lower()
    full = POS_FULL_NAMES.get(tag, tag.capitalize())
    return {"tag": tag, "full": full}


def fix_duplicate_sense_ids(senses: list) -> tuple[list, int]:
    seen = {}
    fixed = 0
    result = []
    for s in senses:
        sid = s.get("sense_id", "")
        if sid in seen:
            seen[sid] += 1
            suffix = chr(ord("a") + seen[sid])  # _b, _c, ...
            s = dict(s, sense_id=f"{sid}_{suffix}")
            fixed += 1
        else:
            seen[sid] = 0
        result.append(s)
    return result, fixed


def migrate(entries, fix_dupes=False):
    pos_fixed = 0
    dupe_fixed = 0

    for e in entries:
        pos = e.get("pos", [])
        if pos and isinstance(pos[0], str):
            e["pos"] = [normalise_pos_tag(t) for t in pos]
            pos_fixed += 1

        if fix_dupes:
            senses, n = fix_duplicate_sense_ids(e.get("senses", []))
            if n:
                e["senses"] = senses
                dupe_fixed += n

    return pos_fixed, dupe_fixed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Preview counts, no writes")
    parser.add_argument("--fix-dupes", action="store_true", help="Also fix duplicate sense_ids")
    parser.add_argument("--lexicon", default=str(LEXICON))
    args = parser.parse_args()

    path = Path(args.lexicon)
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = data if isinstance(data, list) else data.get("entries", [])

    pos_fixed, dupe_fixed = migrate(entries, fix_dupes=args.fix_dupes)

    print(f"POS string→dict conversions: {pos_fixed}")
    if args.fix_dupes:
        print(f"Duplicate sense_id fixes:    {dupe_fixed}")

    if args.dry_run:
        print("(dry-run — no files written)")
        return

    # Backup
    BACKUPS.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUPS / f"lexicon_{ts}_pre_pos_migration.json"
    shutil.copy2(path, backup)
    print(f"Backup written to {backup}")

    # Write
    out = json.dumps(entries if isinstance(data, list) else {**data, "entries": entries},
                     ensure_ascii=False, indent=2)
    path.write_text(out, encoding="utf-8")
    print(f"Lexicon updated: {path}")


if __name__ == "__main__":
    main()
