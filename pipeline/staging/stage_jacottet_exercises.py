#!/usr/bin/env python3
"""
stage_jacottet_exercises.py
Convert raw Jacottet exercises into staged corpus entries.
"""
import json
import hashlib
from pathlib import Path

def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]

def main():
    raw_path = Path("historical/jacottet/jacottet_exercises.json")
    out_path = Path("historical/staged/staged_jacottet_exercises.json")
    
    if not raw_path.exists():
        print(f"ERROR: {raw_path} not found")
        return

    with open(raw_path, "r", encoding="utf-8") as f:
        exercises = json.load(f)

    staged = []
    for ex in exercises:
        uid = _hash(f"{ex['lesson']}|{ex['sesotho']}")
        corpus_id = f"jac1906_ex_{uid}"
        
        staged.append({
            "corpus_id": corpus_id,
            "text_sesotho": ex["sesotho"],
            "text_english": ex["english"],
            "source": "jacottet_1906",
            "metadata": {
                "lesson": ex["lesson"],
                "type": "exercise"
            }
        })

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(staged, f, indent=2, ensure_ascii=False)
    
    print(f"Staged {len(staged)} exercises -> {out_path}")

if __name__ == "__main__":
    main()
