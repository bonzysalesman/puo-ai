#!/usr/bin/env python3
"""
Fix syllables format in lexicon.json
Convert object-format syllables back to string format for schema compliance.
"""

import json
from pathlib import Path

def fix_syllables_format():
    """Fix syllables data format to match schema expectations."""
    
    lexicon_path = Path("data/lexicon.json")
    backup_path = lexicon_path.with_suffix(".backup.json")
    
    print(f"Loading lexicon from {lexicon_path}")
    with open(lexicon_path, 'r', encoding='utf-8') as f:
        lexicon = json.load(f)
    
    print(f"Creating backup at {backup_path}")
    with open(backup_path, 'w', encoding='utf-8') as f:
        json.dump(lexicon, f, indent=2, ensure_ascii=False)
    
    fixed_count = 0
    
    for entry in lexicon:
        if "syllables" in entry and entry["syllables"]:
            new_syllables = []
            for syllable in entry["syllables"]:
                if isinstance(syllable, dict):
                    # Convert object format to string format
                    if "orthographic" in syllable:
                        new_syllables.append(syllable["orthographic"])
                        fixed_count += 1
                    else:
                        # Keep as-is if no orthographic field
                        new_syllables.append(str(syllable))
                else:
                    # Already a string, keep as-is
                    new_syllables.append(syllable)
            
            entry["syllables"] = new_syllables
    
    print(f"Fixed {fixed_count} syllable entries")
    
    # Save the fixed lexicon
    with open(lexicon_path, 'w', encoding='utf-8') as f:
        json.dump(lexicon, f, indent=2, ensure_ascii=False)
    
    print(f"Fixed lexicon saved to {lexicon_path}")

if __name__ == "__main__":
    fix_syllables_format()