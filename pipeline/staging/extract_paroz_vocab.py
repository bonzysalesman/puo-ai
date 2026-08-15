#!/usr/bin/env python3
"""
extract_paroz_vocab.py
Extract vocabulary from OCR'd text files of Paroz (1946).
"""
import json
import re
from pathlib import Path

IN_DIR = "historical/paroz"
OUT_FILE = "historical/paroz/paroz_vocab_raw.json"

# Patterns
# headword (perfect) pos, gloss
# baka (bakile) v.i., to repent
# baki (h- )n. cl.5, coat, jacket (A. baadjie]
# bahélé, n.plur. cl. 1, parents, ancestors [from —hdl6, great]

_ENTRY_RE = re.compile(
    r'^([a-zšôàèéûî\'\-]+(?:,\s+[a-zšôàèéûî\'\-]+)*)'  # headword(s)
    r'(?:\s*\(([^)]+)\))?'                            # (perfect or other)
    r'\s+([a-z. ]+?),?\s+'                            # pos
    r'(.+)$',                                         # gloss
    re.IGNORECASE
)

def parse_line(line):
    line = line.strip()
    if not line or line.startswith('(') or 'TABLE' in line or 'VOCABULARY' in line:
        return None
    
    m = _ENTRY_RE.match(line)
    if m:
        hw, extra, pos, gloss = m.groups()
        return {
            "headword": hw.strip(),
            "extra": extra.strip() if extra else None,
            "pos": pos.strip(),
            "english": gloss.strip(),
            "_raw": line,
            "_parse_ok": True
        }
    return {
        "headword": line.split()[0] if line.split() else "",
        "english": line,
        "_raw": line,
        "_parse_ok": False
    }

def main():
    entries = []
    in_path = Path(IN_DIR)
    for txt_file in sorted(in_path.glob("page_*.txt")):
        with open(txt_file, "r", encoding="utf-8") as f:
            for line in f:
                entry = parse_line(line)
                if entry:
                    entries.append(entry)

    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)
    
    print(f"Extracted {len(entries)} entries -> {OUT_FILE}")

if __name__ == "__main__":
    main()
