#!/usr/bin/env python3
import hashlib
import json
from pathlib import Path

# Expanded POS Map for Mabille
POS_MAP = {
    "n.": ("noun", "Noun"),
    "v.": ("verb", "Verb"),
    "v. n.": ("v. n.", "Verb Neuter"),
    "v. t.": ("v. t.", "Verb Transitive"),
    "adj.": ("adjective", "Adjective"),
    "adv.": ("adverb", "Adverb"),
    "v. i.": ("v. n.", "Verb Neuter"),
    "interj.": ("interjection", "Interjection"),
    "prep.": ("preposition", "Preposition"),
    "conj.": ("conjunction", "Conjunction"),
    "pron.": ("pronoun", "Pronoun"),
    "locat. prep.": ("preposition", "Preposition (Locative)"),
    "possess. part.": ("particle", "Particle (Possessive)"),
    "poss. pron.": ("pronoun", "Pronoun (Possessive)"),
}

def map_pos(raw: str) -> list:
    raw = raw.strip().lower().rstrip(".")
    tag, full = POS_MAP.get(raw + ".", (raw, "Unknown"))
    if full == "Unknown":
        # Try without the trailing dot if it failed
        tag, full = POS_MAP.get(raw, (raw, "Unknown"))
    return [{"tag": tag, "full": full}]

def stable_hash(text: str, length: int = 8) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]

def build_entry(flat: dict) -> dict:
    hw_st = flat["headword"].strip()
    pos_raw = flat.get("pos", "").strip()
    def_en = flat.get("definition", "").strip()

    uid = stable_hash(f"{hw_st}|{def_en}")
    entry_id = f"st_MAB_B13_{uid}"
    sense_id = f"{entry_id}_s1"

    hw_sesotho = [{"orthographic": hw_st, "tone_marked": "", "ipa": "", "tone_pattern": ""}]
    sense = {"sense_id": sense_id, "definition_en": def_en, "sesotho_term": [hw_st]}

    return {
        "entry_id": entry_id,
        "headword_english": "",
        "pos": map_pos(pos_raw),
        "headword_sesotho": hw_sesotho,
        "syllables": [hw_st], # Default syllables to headword
        "morphology": {
            "root": hw_st, 
            "noun_class": "unknown", 
            "derivation": "Historical Entry (Mabille Batch 13)"
        },
        "senses": [sense],
        "thesaurus": {
            "synonyms_en": [],
            "antonyms_en": [],
            "synonyms_st": [],
            "antonyms_st": []
        },
    }

def main():
    input_file = Path("historical/mabille/mabille_batch_13_parsed.json")
    output_file = Path("historical/staged/staged_mabille_batch_13.json")
    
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
    
    with open(output_file, "w") as f:
        json.dump(staged, f, indent=2, ensure_ascii=False)
    print(f"Staged {len(staged)} entries to {output_file}")

if __name__ == "__main__":
    main()
