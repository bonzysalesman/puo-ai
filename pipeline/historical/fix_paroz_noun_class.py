"""Set the noun class of Paroz (1946) entries to the class the book prints.

The staging parse left most Paroz entries with a guessed class: "9" on 320
entries (verbs and adverbs among them), "1/3 [AUDIT_REQUIRED]" on 85, "7",
"14" and "15" on others. Paroz prints the class of every noun in its own
six-class numbering, as Jacottet does, and the lexicon keeps the book's
number for Jacottet, so it does here too:

    cl.1  mo-/ba-  (mōthō, bathō)       cl.4  se-/li-  (sēkolo)
    cl.2  mo-/me-  (mōtsō, mētsō)       cl.5  n-, zero/li-  (ntlō, khomō)
    cl.3  le-/ma-  (lĕjŏè, majŏè)       cl.6  bo-/ma-  (bōhòbè)

Two classes are kept as printed ("5 and 3" for ntlō, "1 or 5" for khaitseli).
Plural-only nouns ("metsi, n. plur. cl.3") take the class printed.

The class is read from each entry's raw line (historical/paroz/paroz_vocab_raw.json,
lined up one-to-one with historical/staged/staged_paroz_final.json), accepting
the OCR spellings of "cl." and of the digit (cl.l, ci.5, ¢l.3, c.5, d. 1, cl.S, 3.5).
All 445 Paroz nouns were checked against the page images (historical/paroz/images)
and against the plural prefix printed beside them; OVERRIDE holds the five
lines the OCR lost or misread. mohlapē is printed cl.1 although its plural is
mē-; the book's class is kept.

Entries that are not nouns lose the guessed class ("unknown"), as in
fix_jacottet_pos.py, unless they also hold senses from other dictionaries.

Usage:
  python pipeline/historical/fix_paroz_noun_class.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import re
import shutil

RAW = "historical/paroz/paroz_vocab_raw.json"
STAGED = "historical/staged/staged_paroz_final.json"

# entry_id: class, read on the page image where the OCR line has none or a wrong one
OVERRIDE = {
    "st_PAR_7c011e24": "1 or 5",  # khaitseli (bo- or li-) n. cl.1 or 5, p.246
    "st_PAR_cc4b17d4": "1",       # mōhlapē (mē) n. cl.1, herd; OCR "cl.i"
    "st_PAR_2aa47a6b": "1",       # ngŏan'eso ... n. cl.1, on a wrapped line
    "st_PAR_aa3308a5": "5",       # qhoboshēanē (li-) n. 'cl. 5, fortress
    "st_PAR_d735f8f2": "2",       # mōsi (mē-) n. cl.2, smoke; OCR "Ci.z"
}

_DIGIT = {"l": "1", "i": "1", "I": "1", "!": "1", "L": "1", "S": "5", "z": "2"}
_D = r"[1-6lIi!LSz]"
_CLASS = re.compile(
    r"\bn\s?[.,]?\s?(?:plur\.?)?\s?[.,]?\s?[‘'¢]?\s?"           # n. / n.plur. / n, ‘
    r"(?:[c¢e]\s?[li1]|[cd]|[li1]|\d)\s?[.,]\s?"                  # cl. ci. ¢l. c. d. 1. 3.
    rf"({_D})(?![\d\w])(?:\s*(and|or|ot)\s*([1-6]))?")


def class_from_line(line):
    """The class printed in a raw Paroz line ("5", "5 and 3", "1 or 5"), or None."""
    m = _CLASS.search(re.sub(r"\[[^\]]*\]?", " ", line))
    if not m:
        return None
    first = _DIGIT.get(m.group(1), m.group(1))
    if not m.group(3):
        return first
    return f"{first} {'or' if m.group(2) in ('or', 'ot') else 'and'} {m.group(3)}"


def _own(entry, sense):
    return str(sense.get("sense_id", "")).startswith(entry["entry_id"])


def apply(lexicon, raw, staged):
    """Set classes in place. Return [(entry_id, old class, new class)]."""
    line_of = {s["entry_id"]: r["_raw"] for s, r in zip(staged, raw) if s.get("entry_id")}
    changes = []
    for e in lexicon:
        eid = e["entry_id"]
        if not eid.startswith("st_PAR_"):
            continue
        is_noun = any(p["tag"] == "noun" for p in e["pos"])
        klass = OVERRIDE.get(eid) or (class_from_line(line_of.get(eid, "")) if is_noun else None)
        old = e["morphology"].get("noun_class")
        if klass:
            new = klass
        elif not is_noun and all(_own(e, s) for s in e["senses"]):
            new = "unknown"
        else:
            continue
        if new != old:
            e["morphology"]["noun_class"] = new
            changes.append((eid, old, new))
    return changes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon = load(args.lexicon)
    changes = apply(lexicon, load(RAW), load(STAGED))
    print(f"Changed the noun class of {len(changes)} Paroz entries.")
    for eid, old, new in changes[:20]:
        print(f"  {eid}: {old} -> {new}")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(args.lexicon, bdir)
    with open(args.lexicon, "w", encoding="utf-8") as f:
        json.dump(lexicon, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon}.")


if __name__ == "__main__":
    main()
