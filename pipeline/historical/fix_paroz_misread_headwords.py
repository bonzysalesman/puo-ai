"""Correct Paroz (1946) headwords and glosses that the OCR misread, keeping their POS.

Found by comparing Paroz with Jacottet and read on the page images
(historical/paroz/images):

    page 240   ana (anne) v.i., to swear              OCR gloss "to sweat"
    page 245   hōla (hōtse or hōlile) v.i., to grow   OCR "héla", the spelling of héla "to mow"
    page 247   kŏala (kŏetsē) v.t., to shut           OCR "Roala"
    page 262   tšōha (tšōhile) v.i., to get frightened  OCR "tsoha", Jacottet's "to rise"

Paroz's ō and ŏ are written ô in the lexicon (qôsa, -tônana).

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

# entry_id: (misread headword, headword, gloss or None to keep, image page)
FIX = {
    "st_PAR_008f290b": ("ana", "ana", "to swear", 240),
    "st_PAR_73801855": ("héla", "hôla", None, 245),
    "st_PAR_84a38409": ("Roala", "kôala", None, 247),
    "st_PAR_1e431485": ("tsoha", "tšôha", None, 262),
}
SOURCE = "Paroz 1946, re-read from the page image, p.{}"


def apply(lexicon):
    """Correct headwords in place. Return [(entry_id, old, new)]; [] when already done."""
    changes = []
    for e in lexicon:
        spec = FIX.get(e["entry_id"])
        if spec is None:
            continue
        _misread, headword, gloss, page = spec
        old = e["headword_sesotho"][0]["orthographic"]
        s = next(s for s in e["senses"] if s["sense_id"].startswith(e["entry_id"]))
        if old == headword and (gloss is None or s["definition_en"] == gloss):
            continue
        if old != headword:
            _set_headword(e, headword)
            e["morphology"]["root"] = headword
        if gloss is not None:
            s["definition_en"] = gloss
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
    print(f"Corrected {len(changes)} Paroz entries:")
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
