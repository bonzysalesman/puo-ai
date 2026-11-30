"""Correct Paroz (1946) headwords that the OCR misread, keeping their POS and gloss.

Read on the page images (historical/paroz/images):

    page 245   hōla (hōtse or hōlile) v.i., to grow, to get old
               OCR had "héla (hétse or hélile)", the spelling of héla "to mow"

Paroz's ō is written ô in the lexicon (qôsa, -tônana).

Usage:
  python pipeline/historical/fix_paroz_misread_headwords.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fix_jacottet_headwords import _set_headword  # noqa: E402

# entry_id: (misread headword, headword, image page)
FIX = {
    "st_PAR_73801855": ("héla", "hôla", 245),
}
SOURCE = "Paroz 1946, headword re-read from the page image, p.{}"


def apply(lexicon):
    """Correct headwords in place. Return [(entry_id, old, new)]; [] when already done."""
    changes = []
    for e in lexicon:
        spec = FIX.get(e["entry_id"])
        if spec is None:
            continue
        _misread, headword, page = spec
        old = e["headword_sesotho"][0]["orthographic"]
        if old == headword:
            continue
        _set_headword(e, headword)
        e["morphology"]["root"] = headword
        s = next(s for s in e["senses"] if s["sense_id"].startswith(e["entry_id"]))
        s["gloss_source"] = SOURCE.format(page)
        changes.append((e["entry_id"], old, headword))
    return changes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    lexicon = json.load(open(args.lexicon, encoding="utf-8"))
    changes = apply(lexicon)
    print(f"Corrected {len(changes)} Paroz headwords:")
    for eid, old, new in changes:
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
