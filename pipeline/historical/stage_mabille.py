#!/usr/bin/env python3
import hashlib, json, re, sys
from pathlib import Path

def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]

def parse_entry(text):
    # This will be delegated to the agent in the next step
    # For now, create a stub that marks the content for parsing
    return {
        "entry_id": f"st_MAB_{_hash(text[:50])}",
        "raw_text": text,
        "status": "pending_parse"
    }

def main():
    input_file = Path(sys.argv[1] if len(sys.argv) > 1 else "historical/mabille/mabille_raw_vision_batch_2.json")
    output_file = Path("historical/mabille/mabille_staged_batch_2.json")
    
    with open(input_file, "r") as f:
        data = json.load(f)
    
    # Just stage the image references for the agent to pick up
    entries = [{"source": item["source"], "status": "pending_parse"} for item in data]
            
    with open(output_file, "w") as f:
        json.dump(entries, f, indent=2)
    print(f"Staged {len(entries)} images for agent processing in {output_file}")

if __name__ == "__main__":
    main()
