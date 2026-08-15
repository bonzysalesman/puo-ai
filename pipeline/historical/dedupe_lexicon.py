import json
import shutil
from pathlib import Path
from datetime import datetime

LEXICON = Path("data/lexicon.json")
BACKUPS = Path("backups")

def deduplicate():
    with open(LEXICON, "r") as f:
        data = json.load(f)

    seen = set()
    cleaned = []
    dupes = 0
    
    for e in data:
        eid = e.get("entry_id")
        # st_MAB_OTHER is a known generic ID used for multiple entries in some batches
        if eid == "st_MAB_OTHER" or eid not in seen:
            if eid != "st_MAB_OTHER":
                seen.add(eid)
            cleaned.append(e)
        else:
            dupes += 1

    print(f"Detected {dupes} duplicates.")
    
    if dupes > 0:
        # Backup
        BACKUPS.mkdir(exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = BACKUPS / f"lexicon_{ts}_pre_dedupe.json"
        shutil.copy2(LEXICON, backup)
        print(f"Backup written to {backup}")

        # Write
        with open(LEXICON, "w", encoding="utf-8") as f:
            json.dump(cleaned, f, ensure_ascii=False, indent=2)
        print(f"Lexicon updated: {LEXICON}")

if __name__ == "__main__":
    deduplicate()
