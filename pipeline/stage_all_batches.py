import json
import os
from pathlib import Path

def stage_all():
    batch_dir = Path("historical/mabille")
    all_staged = []
    for f in batch_dir.glob("batch_*.json"):
        with open(f, "r") as batch_file:
            try:
                data = json.load(batch_file)
                all_staged.extend(data)
            except:
                print(f"Skipping corrupt batch: {f}")
    
    output = Path("historical/mabille/mabille_final_staged.json")
    with open(output, "w") as f:
        json.dump(all_staged, f, indent=2)
    print(f"Successfully staged {len(all_staged)} entries to {output}")

if __name__ == "__main__":
    stage_all()
