#!/usr/bin/env python3
"""
ocr_paroz.py
OCR the vocabulary pages of Paroz (1946).
"""
import fitz
import subprocess
import os
from pathlib import Path

PDF_PATH = "sources/new_ingest/Sotho, Elements of Southern (Paroz) (1946).pdf"
OUT_DIR = "historical/paroz"
VOCAB_PAGES = range(239, 263)  # PDF pp. 240-263

def main():
    if not os.path.exists(PDF_PATH):
        print(f"ERROR: PDF not found: {PDF_PATH}")
        return

    os.makedirs(OUT_DIR, exist_ok=True)
    doc = fitz.open(PDF_PATH)

    for i in VOCAB_PAGES:
        out_file = Path(OUT_DIR) / f"page_{i+1:03d}.txt"
        if out_file.exists():
            print(f"Skipping {out_file.name} (already exists)")
            continue

        print(f"OCRing PDF Page {i+1}...")
        page = doc[i]
        pix = page.get_pixmap(dpi=300)
        tmp_png = f"tmp_paroz_{i+1}.png"
        pix.save(tmp_png)
        
        res = subprocess.run(["tesseract", tmp_png, "stdout", "-l", "eng"], capture_output=True, text=True)
        with open(out_file, "w", encoding="utf-8") as f:
            f.write(res.stdout)
        
        os.remove(tmp_png)

    print(f"OCR completed. Files saved to {OUT_DIR}")

if __name__ == "__main__":
    main()
