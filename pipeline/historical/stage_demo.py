#!/usr/bin/env python3
import hashlib
import json
import sys
from pathlib import Path

POS_MAP = {
    "n.": ("n.", "noun"),
    "v.": ("v.", "verb"),
    "v. n.": ("v. n.", "verb neuter"),
    "v. t.": ("v. t.", "verb transitive"),
    "adj.": ("adj.", "adjective"),
    "adv.": ("adv.", "adverb"),
    "interj.": ("interj.", "interjection"),
    "conj.": ("conj.", "conjunction"),
    "pron.": ("pron.", "pronoun"),
    "part.": ("part.", "particle"),
    "v. i.": ("v. n.", "verb neuter"),
    "v. r.": ("v. r.", "verb reflexive"),
}

def map_pos(raw: str) -> list:
    raw = raw.strip()
    tag, full = POS_MAP.get(raw, (raw, "unknown"))
    return [{"tag": tag, "full": full}]

def stable_hash(text: str, length: int = 8) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]

def build_entry(flat: dict) -> dict:
    hw_st = flat["headword"].strip()
    pos_raw = flat.get("pos", "").strip()
    def_en = flat.get("definition", "").strip()

    uid = stable_hash(f"{hw_st}|{def_en}")
    entry_id = f"st_MAB_DEMO_{uid}"
    sense_id = f"{entry_id}_s1"

    hw_sesotho = [{"orthographic": hw_st, "tone_marked": "", "ipa": "", "tone_pattern": ""}]
    sense = {"sense_id": sense_id, "definition_en": def_en, "sesotho_term": [hw_st]}

    return {
        "entry_id": entry_id,
        "headword_english": "",
        "pos": map_pos(pos_raw) if pos_raw else [],
        "headword_sesotho": hw_sesotho,
        "syllables": [],
        "morphology": {"root": hw_st, "noun_class": "", "derivation": "Historical Entry (Mabille Demo Batch)"},
        "senses": [sense],
        "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []},
    }

def main():
    input_path = sys.argv[1] if len(sys.argv) > 1 else "historical/mabille/batch_demo_raw.json"
    output_path = sys.argv[2] if len(sys.argv) > 2 else "historical/staged/staged_demo.json"
    
    input_file = Path(input_path)
    output_file = Path(output_path)

    if not input_file.exists():
        print(f"Error: {input_file} not found.")
        return

    with open(input_file, "r") as f:
        data = json.load(f)

    flat_entries = []
    for item in data:
        for entry in item["entries"]:
            flat_entries.append(entry)

    staged = [build_entry(e) for e in flat_entries if e.get("headword", "").strip()]

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, "w") as f:
        json.dump(staged, f, indent=2, ensure_ascii=False)
    print(f"Staged {len(staged)} entries to {output_file}")

if __name__ == "__main__":
    main()
