import json
from pathlib import Path

BASE_DIR = Path("/Users/bonzysalesman/nanoclaw-v2/knowledge-work-plugins/linguistics/PUO-AI")

def stage_and_merge():
    parsed_file = BASE_DIR / "historical/mabille/mabille_final_parsed.json"
    lexicon_file = BASE_DIR / "data/lexicon.json"
    
    with open(parsed_file, "r") as f:
        parsed_data = json.load(f)
        
    if not lexicon_file.exists():
        lexicon = []
    else:
        with open(lexicon_file, "r") as f:
            lexicon = json.load(f)
            
    for page in parsed_data:
        for entry in page["entries"]:
            lexicon.append({
                "entry_id": f"st_MAB_{entry['headword']}",
                "headword_sesotho": [{"orthographic": entry['headword']}],
                "senses": [{"definition_en": entry['definition']}],
                "source": "mabille_1900"
            })
            
    with open(lexicon_file, "w") as f:
        json.dump(lexicon, f, indent=2)
    print(f"Successfully integrated {len(lexicon)} entries into lexicon.json")

if __name__ == "__main__":
    stage_and_merge()
