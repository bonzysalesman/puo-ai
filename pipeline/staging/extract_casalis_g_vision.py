#!/usr/bin/env python3
"""
extract_casalis_g_vision.py
Vision-based extraction for Casalis G (pages 93-100).
"""
import json
import subprocess
from pathlib import Path

IMG_DIR = "historical/casalis/g/images"
OUT_FILE = "historical/casalis/g/casalis_g_raw_vision.json"

def ocr_page(path):
    res = subprocess.run(["tesseract", str(path), "stdout", "-l", "eng"], capture_output=True, text=True)
    return res.stdout

def main():
    entries = []
    for i in range(93, 101):
        img = Path(IMG_DIR) / f"page_{i:03d}.png"
        if not img.exists():
            continue
        print(f"Extracting Page {i}...")
        raw = ocr_page(img)
        entries.append({"page": i, "raw": raw})

    with open(OUT_FILE, "w") as f:
        json.dump(entries, f, indent=2)
    print(f"Done. Saved to {OUT_FILE}")

if __name__ == "__main__":
    main()
