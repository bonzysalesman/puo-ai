import json
import shutil
from pathlib import Path
from datetime import datetime

LEXICON = Path("data/lexicon.json")
BACKUPS = Path("backups")

ENGLISH_NOISE = {
    "to", "the", "a", "an", "of", "in", "is", "be", "ho", 
    "lit", "adj", "fig", "v.t", "v.i", "udj", "conj", "prep", 
    "noun", "verb", "adv", "pron", "interj", "part",
    "by", "with", "from", "at", "on", "and", "or", "as",
    "see", "cf", "etc", "cun", "stu", "laz", "for", "two",
    "was", "were", "had", "has", "it", "its"
}

def is_noise(term):
    t = term.strip().lower().rstrip(".")
    # If it's a known noise word
    if t in ENGLISH_NOISE:
        return True
    # If it's a single character and not a vowel (Sesotho vowels are valid particles/pronouns)
    if len(t) == 1 and t not in "aeiou" and not t.isdigit():
        return True
    # If it's just punctuation or symbols
    if not any(char.isalnum() for char in t):
        return True
    return False

def prune_junk():
    with open(LEXICON, "r") as f:
        data = json.load(f)

    cleaned_lexicon = []
    removed_senses = 0
    removed_entries = 0
    
    for entry in data:
        eid = entry.get("entry_id")
        hw_en = entry.get("headword_english", "")
        hw_st_list = entry.get("headword_sesotho", [])
        
        # Check if headword is noise
        hw_is_noise = False
        if not hw_st_list:
            hw_is_noise = True
        elif all(is_noise(h.get("orthographic", "")) for h in hw_st_list):
            hw_is_noise = True
            
        senses = entry.get("senses", [])
        valid_senses = []
        
        for s in senses:
            terms = s.get("sesotho_term", [])
            if terms and all(is_noise(t) for t in terms):
                removed_senses += 1
            else:
                valid_senses.append(s)
        
        # If entry is totally noise or has no senses left
        if hw_is_noise or not valid_senses:
            removed_entries += 1
            continue
            
        entry["senses"] = valid_senses
        cleaned_lexicon.append(entry)

    print(f"Pruned {removed_senses} junk senses.")
    print(f"Removed {removed_entries} empty/noise entries.")
    print(f"Final lexicon size: {len(cleaned_lexicon)}")

    # Backup
    BACKUPS.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUPS / f"lexicon_{ts}_pre_junk_prune.json"
    shutil.copy2(LEXICON, backup)
    print(f"Backup written to {backup}")

    # Write
    with open(LEXICON, "w", encoding="utf-8") as f:
        json.dump(cleaned_lexicon, f, ensure_ascii=False, indent=2)
    print(f"Lexicon updated: {LEXICON}")

if __name__ == "__main__":
    prune_junk()
