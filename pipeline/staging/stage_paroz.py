#!/usr/bin/env python3
"""
stage_paroz.py
Convert flat Paroz vocabulary JSON -> full lexicon schema entries.
"""
import hashlib
import json
import sys
from pathlib import Path
from typing import Optional

ENTRY_PREFIX = "st_PAR_"
SOURCE_TAG = "paroz_1946"

def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]

def stage_entry(entry: dict) -> Optional[dict]:
    hw = entry.get("headword", "").strip()
    if not hw:
        return None

    uid = _hash(f"{hw}|{entry.get('english', '')}")
    entry_id = f"{ENTRY_PREFIX}{uid}"
    sense_id = f"{entry_id}_s1"

    pos_raw = entry.get("pos", "").lower()
    
    # Map POS
    pos_tag = "n."
    pos_full = "noun"
    if "v.t." in pos_raw:
        pos_tag = "v. t."
        pos_full = "verb transitive"
    elif "v.i." in pos_raw:
        pos_tag = "v. n."
        pos_full = "verb neuter"
    elif "v.tt." in pos_raw:
        pos_tag = "v. tt."
        pos_full = "verb doubly transitive"
    elif "adj." in pos_raw:
        pos_tag = "adj."
        pos_full = "adjective"
    elif "adv." in pos_raw:
        pos_tag = "adv."
        pos_full = "adverb"
    elif "prep." in pos_raw:
        pos_tag = "prep."
        pos_full = "preposition"
    elif "conj." in pos_raw:
        pos_tag = "conj."
        pos_full = "conjunction"

    # Morphology
    morphology = {
        "root": hw,
        "derivation": "Historical Entry (Paroz 1946)",
        "noun_class": None
    }
    
    # Check for noun class in pos
    import re
    class_match = re.search(r"cl\.\s*(\d+)", pos_raw)
    if class_match:
        morphology["noun_class"] = class_match.group(1)

    return {
        "entry_id": entry_id,
        "headword_english": "",
        "pos": [{"tag": pos_tag, "full": pos_full}],
        "headword_sesotho": [{
            "orthographic": hw,
            "tone_marked": "",
            "ipa": "",
            "tone_pattern": ""
        }],
        "syllables": [],
        "morphology": morphology,
        "senses": [{
            "sense_id": sense_id,
            "definition_en": entry.get("english", "").strip(),
            "sesotho_term": [hw]
        }],
        "thesaurus": {},
        "source": SOURCE_TAG
    }

def main():
    in_path = Path("historical/paroz/paroz_vocab_raw.json")
    out_path = Path("historical/staged/staged_paroz_final.json")
    
    if not in_path.exists():
        print(f"ERROR: {in_path} not found")
        return

    with open(in_path, "r", encoding="utf-8") as f:
        entries = json.load(f)

    staged = []
    for entry in entries:
        staged_entry = stage_entry(entry)
        if staged_entry:
            staged.append(staged_entry)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(staged, f, indent=2, ensure_ascii=False)
    
    print(f"Staged {len(staged)} entries -> {out_path}")

if __name__ == "__main__":
    main()
