"""Add Mabille PDF p. 66 (Cha to Chacho, the start of C), which no batch had read.

Batch 6 ends with B on p. 65 and batch 7 starts at Chachōlōtsa on p. 67.
historical/mabille/mabille_p66_read.tsv holds the 19 entries printed in
between, read on the image of
sources/pdfs/Mabille_Adolphe_Sesuto_English_Dictionary.pdf, in the format of
add_mabille_pp89_91.py, whose apply this reuses. Misprints are kept as
printed ("to burn it or for"); letters the scan breaks ("the meat is burn:")
are read as the word they belong to.

Usage:
  python pipeline/historical/add_mabille_p66.py [--dry-run]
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

DATA = "historical/mabille/mabille_p66_read.tsv"
PREFIX = "st_MAB_P66_"
DERIVATION = "Historical Entry (Mabille p. 66)"

_POS = dict(pp._POS, **{"adj.": ("adjective", [])})


def pos_items(label):
    if label.startswith("="):
        return [_item(label[1:], [], None)]
    tag, feats = _POS[label]
    return [_item(tag, feats, label)]


def load_rows(path=DATA):
    return pp.load_rows(path)


def apply(lexicon, removed, rows):
    """Return (lexicon, changed ids). Safe to re-run."""
    return pp.apply(lexicon, removed, rows, prefix=PREFIX, derivation=DERIVATION, pos=pos_items)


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
    print(f"Lexicon {n} -> {len(lexicon)}; wrote {len(changed)} entries.")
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
