#!/usr/bin/env python3
"""
Enrich skeletal lexicon entries with POS, Noun Class, and Syllables using LinguisticKernel.
Only updates entries in the provided IDs list.
"""

import json
import sys
import os
import argparse
from pathlib import Path
from datetime import datetime
import shutil

# Add project root to path
sys.path.append(os.getcwd())
from pipeline.linguistics.linguistics import LinguisticKernel

LEXICON = Path("data/lexicon.json")
BACKUPS = Path("backups")

def enrich_skeletal(ids_file, lexicon_path):
    with open(ids_file, "r") as f:
        target_ids = set(line.strip() for line in f if line.strip())

    with open(lexicon_path, "r") as f:
        lexicon = json.load(f)

    kernel = LinguisticKernel(
        taxonomy_path="data/SEMANTIC_TAXONOMY.json",
        bridge_path="data/REHABILITATION_BRIDGE.json"
    )

    updated_count = 0
    
    for entry in lexicon:
        eid = entry.get("entry_id")
        if eid in target_ids:
            hw_st = entry.get("headword_sesotho", [])
            eng_hint = entry.get("headword_english", "")
            
            profile = kernel.get_profile(hw_st, eng_hint)
            
            # Update Syllables if empty
            if not entry.get("syllables"):
                entry["syllables"] = [h.get("orthographic", "").strip() for h in hw_st if h.get("orthographic")]
            
            # Update POS if empty
            if not entry.get("pos"):
                pos_tag = profile.get("pos", "noun")
                full_pos = "Noun" if pos_tag == "noun" else "Verb"
                entry["pos"] = [{"tag": pos_tag, "full": full_pos}]
            
            # Update Morphology
            if "morphology" not in entry:
                entry["morphology"] = {}
            
            # Only update if current is None or empty
            curr_nc = entry["morphology"].get("noun_class")
            if curr_nc in (None, "", "None", "unknown"):
                entry["morphology"]["noun_class"] = profile.get("noun_class", "unknown")
            
            curr_root = entry["morphology"].get("root")
            if curr_root in (None, "", "None"):
                entry["morphology"]["root"] = profile.get("root", "").lstrip("-")

            updated_count += 1

    return lexicon, updated_count

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ids", required=True, help="File containing entry_ids to update")
    parser.add_argument("--lexicon", default=str(LEXICON))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    lexicon, count = enrich_skeletal(args.ids, args.lexicon)
    print(f"Prepared enrichment for {count} entries.")

    if args.dry_run:
        print("(dry-run - no files written)")
        return

    # Backup
    BACKUPS.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUPS / f"lexicon_{ts}_pre_skeletal_enrichment.json"
    shutil.copy2(args.lexicon, backup)
    print(f"Backup written to {backup}")

    # Write
    with open(args.lexicon, "w", encoding="utf-8") as f:
        json.dump(lexicon, f, ensure_ascii=False, indent=2)
    print(f"Lexicon updated: {args.lexicon}")

if __name__ == "__main__":
    main()
