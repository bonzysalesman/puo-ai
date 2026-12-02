#!/usr/bin/env python3
import json
import re
from pathlib import Path

# Regular expression to match Mabille dictionary entry start
# Matches: Headword, optional (from ...), comma/period, POS tag
# Allows headwords with diacritics, numbers (OCR artifacts for macrons/accents), hyphens, and apostrophes
ENTRY_START_PAT = re.compile(
    r'(?:^|\n)([Hh][A-Za-z0-9šŠāēōīūéèëòô\-\’\'\!]+(?:\s+[A-Za-z0-9šŠāēōīūéèëòô\-\’\']+){0,4})\s*(?:\([^\)]+\))?\s*[,;\.]\s*(v\.\s*[tnir]\.?|dem\.\s*pron\.?(?:\s+neut\.\s+gend\.?(?:\s+sing\.?)?)?|ind\.\s*pron\.?|interr\.\s*pron\.?|poss\.\s*pron\.?|locat\.\s*prep\.?|possess\.\s*part\.?|aux\.\s*verb|n\.\s+and\s+adv\.?|n\.|v\.|adj\.|adv\.|prep\.|conj\.|pron\.|interj\.)',
)

# Known replacements for OCR noise in headwords
HEADWORD_CLEANUPS = {
    # Page 97 Left
    "N6la": "Hola",
    # Page 97 Right
    "fola": "Hola",
    "folane": "Holane",
    "16le": "Hole",
    "olēha": "Holēha",
    "olima": "Holima",
    "olofala": "Holofala",
    "olola": "Holola",
    "olētsa": "Holētsa",
    "oma": "Homa",
    # Page 98 Right
    "onyētla": "Honyētla",
    "onyopetsa": "Honyopetsa",
    "joo": "Hoo",
    "opa": "Hopa",
    "ope": "Hope",
    "opōla": "Hopōla",
    "opolo": "Hopolo",
    "oqisa": "Hoqisa",
    "fora": "Hora",
    "ora": "Hora",
    # Page 101 Right
    "aba-hlabane": "Hlaba-hlabane",
    "abana": "Hlabana",
    "jabanēlano": "Hlabanēlano",
    "jabanelo": "Hlabanelo",
}

def clean_headword(hw: str) -> str:
    hw = hw.strip()
    # Apply direct mapped corrections
    if hw in HEADWORD_CLEANUPS:
        return HEADWORD_CLEANUPS[hw]
    # Replace OCR digits that represent macrons
    hw = hw.replace("6", "o").replace("8", "o")
    # Title case it if it was completely lowercase (e.g. olēha -> Holēha after cleanup)
    if hw.islower():
        hw = hw.capitalize()
    return hw

def parse_page_raw(raw_text: str, source_name: str):
    # Find all matches
    matches = list(ENTRY_START_PAT.finditer(raw_text))
    entries = []
    
    for i, match in enumerate(matches):
        hw_raw = match.group(1).strip()
        pos_raw = match.group(2).strip()
        start_idx = match.end()
        
        # End index is the start of the next match, or end of text
        end_idx = matches[i+1].start() if i + 1 < len(matches) else len(raw_text)
        
        definition = raw_text[start_idx:end_idx].strip()
        # Clean up double newlines and whitespaces
        definition = re.sub(r'\s+', ' ', definition)
        definition = definition.strip(",;.- ")
        
        hw_clean = clean_headword(hw_raw)
        
        # Skip empty or garbage matches
        if len(hw_clean) > 1 and len(definition) > 3:
            entries.append({
                "headword": hw_clean,
                "pos": pos_raw,
                "definition": definition
            })
            
    print(f"Parsed {source_name}: Found {len(entries)} entries.")
    return entries

def main():
    input_file = Path("historical/mabille/mabille_batch_13_raw.json")
    output_file = Path("historical/mabille/mabille_batch_13_parsed.json")
    
    if not input_file.exists():
        print(f"Error: {input_file} not found.")
        return
        
    with open(input_file, "r") as f:
        data = json.load(f)
        
    parsed_data = []
    total_entries = 0
    
    for page in data:
        source = page["source"]
        raw = page["raw"]
        entries = parse_page_raw(raw, source)
        total_entries += len(entries)
        parsed_data.append({
            "source": source,
            "entries": entries
        })
        
    with open(output_file, "w") as f:
        json.dump(parsed_data, f, indent=2, ensure_ascii=False)
        
    print(f"Parsing complete. Recovered {total_entries} structured entries saved to {output_file}")

if __name__ == "__main__":
    main()
