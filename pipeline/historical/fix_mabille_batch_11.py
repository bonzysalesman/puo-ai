"""Re-read Mabille batch 11 (PDF pp. 87-88, Ha to Hafōtsa) on the page images.

Batch 11 was transcribed by a vision model and its labels were half lost.
Read against the page, it changed text ("Haba, v. n. ... habēlla, v. t., to
go straight to" for "Haba, v. t. ... habèlla, v. t., to go quickly to";
"ha e le, as for" for "ha e se, except"; "a skirt" for "a skin"), took the
second Ha's sub-form "hoa" for an entry of its own, and skipped the G
section at the top of p. 87 (Galasi, Gansi, Gauda, Goè, Goa).

historical/mabille/mabille_batch_11_reread.tsv holds the 45 entries printed
on pp. 87-88, in the format of add_mabille_pp89_91.py, which this reuses:

  - st_MAB_B11_*: the batch 11 entry the row corrects (35 rows);
  - st_MAB_B11_*_s1: a batch 11 entry merged as a sense of a Jacottet entry
    (Ha conj., Habeli, Habo, Habonolo, Hae n.); only that sense is
    corrected, and its staged entry goes in the host's merged_from;
  - st_MAB_P87_*: the five G entries, added.

The rest of batch 11 (Hahaba to Hahōlōha on p. 89, and Haha) is in
add_mabille_pp89_91.py. "hoa" is recorded as removed.

Usage:
  python pipeline/historical/fix_mabille_batch_11.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import add_mabille_pp89_91 as pp  # noqa: E402
from fix_paroz_pos import _item  # noqa: E402

DATA = "historical/mabille/mabille_batch_11_reread.tsv"
PREFIX = "st_MAB_P87_"
SOURCE = "Mabille, re-read from the page image, PDF p.{}"
DERIVATION = "Historical Entry (Mabille Batch 11)"
REASON = "mabille_b11_fragment"
FRAGMENTS = ["st_MAB_B11_79bc9e47"]  # hoa: a sub-form in the gloss of the second Ha

_POS = dict(pp._POS, **{
    "locat. prep.": ("preposition", ["locative"]),
    "adv. of negation": ("adverb", []),
    "possess. part.": ("particle", ["possessive"]),
})


def pos_items(label):
    if label.startswith("="):
        return [_item(label[1:], [], None)]
    tag, feats = _POS[label]
    return [_item(tag, feats, label)]


def load_rows(path=DATA):
    return pp.load_rows(path)


def apply(lexicon, removed, rows):
    """Return (lexicon, newly_removed, changed ids). Safe to re-run."""
    lexicon, changed = pp.apply(lexicon, removed, rows, prefix=PREFIX, derivation=DERIVATION,
                                source=SOURCE, pos=pos_items)
    newly_removed = [dict(e, removed_reason=REASON) for e in lexicon if e["entry_id"] in FRAGMENTS]
    changed += [e["entry_id"] for e in newly_removed]
    return [e for e in lexicon if e["entry_id"] not in FRAGMENTS], newly_removed, changed


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon, removed = load(args.lexicon), load(args.removed)
    n = len(lexicon)
    lexicon, newly_removed, changed = apply(lexicon, removed, load_rows())
    print(f"Lexicon {n} -> {len(lexicon)}; wrote {len(changed)} entries and senses; "
          f"recorded {len(newly_removed)} as removed.")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    for obj, path in ((lexicon, args.lexicon), (removed + newly_removed, args.removed)):
        shutil.copy2(path, bdir)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon} and {args.removed}.")


if __name__ == "__main__":
    main()
