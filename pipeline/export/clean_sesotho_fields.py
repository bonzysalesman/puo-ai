"""Apply sesotho_clean to every Sesotho headword, syllable copy and sense term.

Writes a review list of values that still look wrong after cleaning.

Usage:
  python pipeline/export/clean_sesotho_fields.py --dry-run
  python pipeline/export/clean_sesotho_fields.py
"""
import argparse
import collections
import datetime
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sesotho_clean import clean_sesotho, review_flags  # noqa: E402


def clean_entry(entry, stats, changes=None):
    def log(field, old, new):
        if changes is not None:
            changes.append({"entry_id": entry.get("entry_id"), "field": field, "old": old, "new": new})

    heads = entry.get("headword_sesotho", [])
    old_first = heads[0].get("orthographic", "") if heads and isinstance(heads[0], dict) else None
    for h in heads:
        if isinstance(h, dict) and isinstance(h.get("orthographic"), str):
            new = clean_sesotho(h["orthographic"])
            if new != h["orthographic"]:
                log("headword", h["orthographic"], new)
                h["orthographic"] = new
                stats["headwords_changed"] += 1
    # syllables that are just a copy of the headword follow it
    if old_first is not None and entry.get("syllables") == [old_first]:
        new_first = heads[0]["orthographic"]
        if new_first != old_first:
            entry["syllables"] = [new_first]
            stats["syllables_changed"] += 1
    for sense in entry.get("senses", []):
        terms = sense.get("sesotho_term")
        if not isinstance(terms, list):
            continue
        cleaned, seen = [], set()
        for t in terms:
            nt = clean_sesotho(t) if isinstance(t, str) else t
            if nt != t:
                stats["terms_changed"] += 1
                log("term", t, nt)
            if isinstance(nt, str) and (not nt or nt in seen):
                stats["terms_dropped_empty_or_duplicate"] += 1
                continue
            seen.add(nt)
            cleaned.append(nt)
        sense["sesotho_term"] = cleaned


def review_records(lexicon):
    out = []
    for e in lexicon:
        values = [("headword", h.get("orthographic", "")) for h in e.get("headword_sesotho", [])
                  if isinstance(h, dict)]
        values += [("term", t) for s in e.get("senses", []) for t in s.get("sesotho_term", [])
                   if isinstance(t, str)]
        seen = set()
        for field, v in values:
            flags = review_flags(v)
            if flags and v not in seen:
                seen.add(v)
                out.append({"entry_id": e.get("entry_id"), "headword_english": e.get("headword_english"),
                            "field": field, "value": v, "flags": flags})
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--review-file", default="reports/sesotho_cleanup_review.json")
    p.add_argument("--changes-file", default="reports/sesotho_cleanup_changes.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    with open(args.lexicon, encoding="utf-8") as f:
        lexicon = json.load(f)
    stats, changes = collections.Counter(), []
    for e in lexicon:
        clean_entry(e, stats, changes)
    review = review_records(lexicon)
    keys = collections.Counter(
        (str(e.get("headword_english", "")).lower(),
         (e.get("headword_sesotho") or [{}])[0].get("orthographic", "").lower())
        for e in lexicon
    )
    for k, v in sorted(stats.items()):
        print(f"  {k}: {v}")
    print(f"  values still needing review: {len(review)} "
          f"({dict(collections.Counter(f for r in review for f in r['flags']))})")
    print(f"  headword pairs now shared by more than one entry: {sum(1 for v in keys.values() if v > 1)}")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(args.lexicon, bdir)
    with open(args.lexicon, "w", encoding="utf-8") as f:
        json.dump(lexicon, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.makedirs(os.path.dirname(args.review_file) or ".", exist_ok=True)
    with open(args.review_file, "w", encoding="utf-8") as f:
        json.dump(review, f, indent=2, ensure_ascii=False)
    with open(args.changes_file, "w", encoding="utf-8") as f:
        json.dump(changes, f, indent=2, ensure_ascii=False)
    print(f"Backed up to {bdir}; wrote {args.lexicon}, {args.review_file}, {args.changes_file}.")


if __name__ == "__main__":
    main()
