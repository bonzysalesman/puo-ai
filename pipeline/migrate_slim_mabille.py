"""
One-shot migration: scaffold 37 slim Mabille entries (st_MAB_*) to full schema compliance.

These entries were injected with a minimal schema (missing headword_english, pos, syllables,
morphology, thesaurus, and sense sub-fields). This script adds empty/stub values for all
required fields so the lexicon passes schema validation. Content can be enriched later.
"""

import json
import re
import shutil
import datetime
import os

LEXICON_PATH = "data/lexicon.json"
REQUIRED_ENTRY = {"entry_id", "headword_english", "pos", "headword_sesotho", "syllables", "morphology", "senses", "thesaurus"}


def derive_headword_english(entry: dict) -> str:
    """Extract a usable English headword stub from definition_en."""
    senses = entry.get("senses", [])
    if senses:
        defn = senses[0].get("definition_en", "")
        # Take text before first comma, semicolon, or period; strip leading 'to '
        stub = re.split(r"[,;.]", defn)[0].strip()
        if stub and stub.lower() not in ("placeholder for further content", "parsed historical definition."):
            return stub
    # Fallback: use orthographic as-is
    ort = entry.get("headword_sesotho", [{}])[0].get("orthographic", "")
    return ort.title() if ort else ""


def scaffold_entry(entry: dict) -> dict:
    """Return entry with all required fields filled in (non-destructive — existing values kept)."""
    entry.setdefault("headword_english", derive_headword_english(entry))
    entry.setdefault("pos", [])
    entry.setdefault("syllables", [])
    entry.setdefault("morphology", {
        "root": "",
        "derivation": "Historical Entry (Mabille)",
        "noun_class": "",
    })
    entry.setdefault("thesaurus", {
        "synonyms_en": [],
        "antonyms_en": [],
        "synonyms_st": [],
        "antonyms_st": [],
    })

    # Ensure morphology has the three required keys
    m = entry["morphology"]
    m.setdefault("root", "")
    m.setdefault("derivation", "Historical Entry (Mabille)")
    m.setdefault("noun_class", "")

    # Ensure headword_sesotho items have all required sub-fields
    for hw in entry.get("headword_sesotho", []):
        hw.setdefault("tone_marked", "")
        hw.setdefault("ipa", "")
        hw.setdefault("tone_pattern", "")

    # Scaffold senses: add sense_id and sesotho_term if missing
    ort = entry.get("headword_sesotho", [{}])[0].get("orthographic", "")
    for idx, sense in enumerate(entry.get("senses", []), start=1):
        sense.setdefault("sense_id", f"{entry['entry_id']}_S{idx:02d}")
        sense.setdefault("sesotho_term", [ort] if ort else [])

    return entry


def main():
    with open(LEXICON_PATH, encoding="utf-8") as f:
        entries = json.load(f)

    broken_idx = [
        i for i, e in enumerate(entries)
        if not REQUIRED_ENTRY.issubset(e.keys())
    ]

    if not broken_idx:
        print("No broken entries found — nothing to do.")
        return

    # Backup
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f"backups/lexicon_{ts}_pre_slim_mabille_fix.json"
    shutil.copy2(LEXICON_PATH, backup_path)
    print(f"Backup written: {backup_path}")

    # Patch
    for i in broken_idx:
        entries[i] = scaffold_entry(entries[i])

    with open(LEXICON_PATH, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)

    print(f"Scaffolded {len(broken_idx)} slim entries.")
    print("Run `make test` to verify.")


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    main()
