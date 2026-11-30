"""Correct the POS of Mabille entries that were staged as nouns by default.

The Mabille batches tag an entry "noun" when its line prints no label. Some
of those lines are cross-references to an entry of another part of speech;
they take that entry's tag here.

    E(e)mpa   "(e mpa) but; see empa."   empa is a conjunction

Usage:
  python pipeline/historical/fix_mabille_pos.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fix_paroz_pos import _item  # noqa: E402

# entry_id: tags the entry should carry
FIX = {
    "st_MAB_B9_5acb88f6": ["conjunction"],
}


def apply(lexicon):
    """Re-tag in place. Return [(entry_id, old tags, new tags)]; [] when already done."""
    changes = []
    for e in lexicon:
        tags = FIX.get(e["entry_id"])
        if tags is None or [p["tag"] for p in e["pos"]] == tags:
            continue
        old = [p["tag"] for p in e["pos"]]
        e["pos"] = [_item(t, [], None) for t in tags]
        if "noun" not in tags:
            e["morphology"]["noun_class"] = "unknown"
        changes.append((e["entry_id"], old, tags))
    return changes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    lexicon = json.load(open(args.lexicon, encoding="utf-8"))
    changes = apply(lexicon)
    print(f"Re-tagged {len(changes)} Mabille entries:")
    for eid, old, new in changes:
        print(f"  {eid}: {' + '.join(old)} -> {' + '.join(new)}")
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
