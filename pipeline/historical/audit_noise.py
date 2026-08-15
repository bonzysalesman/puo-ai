import json
from pathlib import Path

LEXICON = Path("data/lexicon.json")

ENGLISH_NOISE = {
    "to", "the", "a", "an", "of", "in", "is", "be", "ho", 
    "lit", "adj", "fig", "v.t", "v.i", "udj", "conj", "prep", 
    "noun", "verb", "adv", "pron", "interj", "part",
    "by", "with", "from", "at", "on", "and", "or", "as"
}

def is_noise(term):
    t = term.strip().lower().rstrip(".")
    if t in ENGLISH_NOISE:
        return True
    if len(t) == 1 and not t.isalnum():
        return True
    return False

def audit_noise():
    with open(LEXICON, "r") as f:
        data = json.load(f)
    
    noise_entries = 0
    noise_senses = 0
    
    for e in data:
        eid = e.get("entry_id")
        senses = e.get("senses", [])
        
        junk_senses = []
        for i, s in enumerate(senses):
            terms = s.get("sesotho_term", [])
            if terms and all(is_noise(t) for t in terms):
                junk_senses.append(i)
        
        if junk_senses:
            noise_entries += 1
            noise_senses += len(junk_senses)
            if noise_entries <= 10:
                print(f"Entry {eid}: Junk Senses at indices {junk_senses}")
                for i in junk_senses:
                    print(f"  Sense {i}: {senses[i].get('sesotho_term')}")

    print(f"\nTotal Noise Entries: {noise_entries}")
    print(f"Total Noise Senses: {noise_senses}")

if __name__ == "__main__":
    audit_noise()
