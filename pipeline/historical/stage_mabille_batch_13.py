#!/usr/bin/env python3
import hashlib
import json
from pathlib import Path

# Expanded POS Map for Mabille (canonical lexicon.schema.json format)
POS_MAP = {
    "n.": [("noun", "Noun", [], "n.")],
    "v.": [("verb", "Verb", [], "v.")],
    "v. n.": [("verb", "Verb (intransitive)", ["intransitive"], "v. n.")],
    "v. t.": [("verb", "Verb (transitive)", ["transitive"], "v. t.")],
    "v. r.": [("verb", "Verb (reflexive)", ["reflexive"], "v. r.")],
    "v. i.": [("verb", "Verb (intransitive)", ["intransitive"], "v. i.")],
    "aux. verb": [("verb", "Verb", [], "aux. verb")],
    "adj.": [("adjective", "Adjective", [], "adj.")],
    "adv.": [("adverb", "Adverb", [], "adv.")],
    "n. and adv.": [("noun", "Noun", [], "n."), ("adverb", "Adverb", [], "adv.")],
    "interj.": [("interjection", "Interjection", [], "interj.")],
    "prep.": [("preposition", "Preposition", [], "prep.")],
    "conj.": [("conjunction", "Conjunction", [], "conj.")],
    "pron.": [("pronoun", "Pronoun", [], "pron.")],
    "dem. pron.": [("pronoun", "Pronoun", [], "dem. pron.")],
    "ind. pron.": [("pronoun", "Pronoun", [], "ind. pron.")],
    "interr. pron.": [("pronoun", "Pronoun", [], "interr. pron.")],
    "locat. prep.": [("preposition", "Preposition (locative)", ["locative"], "locat. prep.")],
    "possess. part.": [("particle", "Particle (possessive)", ["possessive"], "possess. part.")],
    "poss. pron.": [("pronoun", "Pronoun (possessive)", ["possessive"], "poss. pron.")],
}

def map_pos(raw: str) -> list:
    norm = " ".join(raw.strip().lower().split())
    norm = norm.replace("v.t", "v. t").replace("v.n", "v. n").replace("v.r", "v. r").replace("v.i", "v. i")
    if norm.startswith("dem. pron"):
        norm = "dem. pron."
    elif norm.startswith("n. and adv"):
        norm = "n. and adv."
    elif not norm.endswith(".") and norm != "aux. verb":
        norm_dot = norm + "."
        if norm_dot in POS_MAP:
            norm = norm_dot
    items = POS_MAP.get(norm)
    if not items:
        return [{"tag": "unknown", "full": "Unknown", "source_tag": raw.strip()}]
    out = []
    for tag, full, feats, src in items:
        d = {"tag": tag, "full": full}
        if feats:
            d["features"] = feats
        if src != tag:
            d["source_tag"] = src
        out.append(d)
    return out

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
