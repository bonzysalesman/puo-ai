"""Remove lexicon entries that carry no lexical content.

An entry is junk when:
  * placeholder:  its headword is a page marker (MABILLE_page_021_left_A) or
                  every definition is placeholder text ("Parsed historical definition.")
  * no_letters:   neither headword nor any definition contains a letter ("8-10", "34: 3-4")
  * misparse:     no definition contains a letter AND the "Sesotho" headword is
                  not a Sesotho word: empty/1-2 letters ("ho (", "ho 216"), a
                  single English word ("illness", "Causative"), or in MANUAL_JUNK
Entries whose definitions lost their letters but whose headword is a real
Sesotho word ("lentsoe (3)") are kept and listed for review instead.

Removed entries are appended to data/lexicon.removed.json with the reason, and
any attestations on their senses move to data/attestations.quarantine.json.

Usage:
  python pipeline/export/delete_junk_entries.py --dry-run
  python pipeline/export/delete_junk_entries.py
"""
import argparse
import collections
import datetime
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from headword_check import DEFAULT_WORDLISTS, load_wordlist  # noqa: E402

LETTERS = re.compile(r"[a-zA-Zôêéèëöüš]")
WORDS = re.compile(r"[a-zA-Zôêéèëöüš]+")
PAGE_MARKER = re.compile(r"^[A-Z]+_page_\d+")
PLACEHOLDER = re.compile(r"^(parsed historical definition|placeholder for further content)\.?$", re.I)
# Reviewed by hand: OCR garble that is neither Sesotho nor a listed English word.
MANUAL_JUNK = {"inorning", "vant", "ho so"}


def _orth(entry):
    hs = entry.get("headword_sesotho") or []
    return hs[0].get("orthographic", "") if hs and isinstance(hs[0], dict) else ""


def classify(entry, english_words):
    """Return (verdict, reason): verdict is 'junk', 'review' or None."""
    orth = _orth(entry)
    defs = [str(s.get("definition_en", "")).strip() for s in entry.get("senses", [])]
    if PAGE_MARKER.match(orth) or (defs and all(PLACEHOLDER.match(d) or not d for d in defs)
                                   and any(PLACEHOLDER.match(d) for d in defs)):
        return "junk", "placeholder"
    if any(LETTERS.search(d) for d in defs):
        return None, None
    if not LETTERS.search(orth):
        return "junk", "no_letters"
    words = WORDS.findall(orth)
    if sum(len(w) for w in words) <= 2 or orth.strip().lower() in MANUAL_JUNK:
        return "junk", "misparse_no_headword"
    if len(words) == 1 and words[0].lower() in english_words:
        return "junk", "misparse_english_in_sesotho_slot"
    return "review", "definition_lost"


def delete_junk(lexicon, attestations, english_words):
    kept, removed, review = [], [], []
    for e in lexicon:
        verdict, reason = classify(e, english_words)
        if verdict == "junk":
            removed.append(dict(e, removed_reason=reason))
        else:
            kept.append(e)
            if verdict == "review":
                review.append({"entry_id": e["entry_id"], "headword_sesotho": _orth(e), "reason": reason})
    gone = {s.get("sense_id") for e in removed for s in e.get("senses", [])}
    atts = [a for a in attestations if a.get("sense_id") not in gone]
    quarantined = [dict(a, quarantine_reason="sense_removed_as_junk")
                   for a in attestations if a.get("sense_id") in gone]
    return kept, removed, atts, quarantined, review


def _load(path, default=None):
    if default is not None and not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _dump(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--attestations", default="data/attestations.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--quarantine", default="data/attestations.quarantine.json")
    p.add_argument("--review-file", default="reports/lost_definition_review.json")
    p.add_argument("--wordlist", default=",".join(DEFAULT_WORDLISTS))
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    words = load_wordlist([x for x in args.wordlist.split(",") if x])
    if not words:
        raise SystemExit("No English word list found; pass --wordlist.")
    lexicon, atts = _load(args.lexicon), _load(args.attestations)
    kept, removed, atts_out, quarantined, review = delete_junk(lexicon, atts, words)
    print(f"Entries: {len(lexicon)} -> {len(kept)} ({len(removed)} removed)")
    for reason, n in collections.Counter(e["removed_reason"] for e in removed).most_common():
        print(f"  {reason}: {n}")
    print(f"  attestations quarantined: {len(quarantined)}")
    print(f"  kept but definition lost (review): {len(review)}")
    if args.dry_run:
        for e in removed:
            print(f"    - {e['removed_reason']:34} {_orth(e)!r}")
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    for path in (args.lexicon, args.attestations):
        shutil.copy2(path, bdir)
    _dump(kept, args.lexicon)
    _dump(atts_out, args.attestations)
    _dump(_load(args.removed, []) + removed, args.removed)
    if quarantined:
        _dump(_load(args.quarantine, []) + quarantined, args.quarantine)
    os.makedirs(os.path.dirname(args.review_file) or ".", exist_ok=True)
    _dump(review, args.review_file)
    print(f"Backed up to {bdir}; wrote {args.lexicon}, {args.attestations}, {args.removed}.")


if __name__ == "__main__":
    main()
