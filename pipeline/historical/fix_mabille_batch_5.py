"""Re-read Mabille batch 5 (PDF pp. 59-62, Bothapisi to Botsoali) on the page images.

Batch 5 was transcribed by a vision model. This re-reads pp. 59-62 against the
page images and normalizes the 153 batch 5 entries: POS labels now carry the
printed tag as source_tag (e.g. "n.", "v. t.", "v. n.", "v. r.", "adv.")
with normalized tag/full/features, instead of the unlabelled forms injected
earlier.

historical/mabille/mabille_batch_5_reread.tsv holds the 153 entries printed on
those pages, read on the page images, in the format of add_mabille_pp89_91.py,
which fix_mabille_batch_5.py reuses. All 153 rows correct existing entries;
no new entries are added and no entries are removed.

Usage:
  python pipeline/historical/fix_mabille_batch_5.py [--dry-run]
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

DATA = "historical/mabille/mabille_batch_5_reread.tsv"
PREFIX = "st_MAB_B5_"
SOURCE = "Mabille, re-read from the page image, PDF p.{}"
DERIVATION = "Historical Entry (Mabille Batch 5)"

_POS = dict(pp._POS, **{"v. r.": ("verb", ["reflexive"])})


def pos_items(label):
    if label.startswith("="):
        return [_item(label[1:], [], None)]
    tag, feats = _POS[label]
    return [_item(tag, feats, label)]


def load_rows(path=DATA):
    return pp.load_rows(path)


def apply(lexicon, removed, rows):
    """Return (lexicon, changed ids). Safe to re-run; adds no entry."""
    # no row is new: every ID must already be an entry
    return pp.apply(lexicon, removed, rows, prefix="\0", derivation=DERIVATION, source=SOURCE, pos=pos_items)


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
    lexicon, changed = apply(lexicon, removed, load_rows())
    print(f"Lexicon {n} -> {len(lexicon)}; wrote {len(changed)} entries and senses.")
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
