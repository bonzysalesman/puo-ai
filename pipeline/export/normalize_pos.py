"""Rewrite every lexicon entry's `pos` into canonical form (see pos.py).

Usage:
  python pipeline/export/normalize_pos.py --dry-run
  python pipeline/export/normalize_pos.py
"""
import argparse
import collections
import datetime
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pos import canonicalize_pos  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    with open(args.lexicon, encoding="utf-8") as f:
        lexicon = json.load(f)
    before = collections.Counter(str(x.get("tag")) for e in lexicon for x in e.get("pos", []))
    changed = 0
    for e in lexicon:
        new = canonicalize_pos(e.get("pos"))
        if new != e.get("pos"):
            e["pos"] = new
            changed += 1
    after = collections.Counter(x["tag"] for e in lexicon for x in e["pos"])
    print(f"Distinct tags: {len(before)} -> {len(after)}; entries changed: {changed}")
    for tag, n in after.most_common():
        print(f"  {tag}: {n}")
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
