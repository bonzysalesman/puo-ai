#!/usr/bin/env python3
"""
general_vision_extractor.py
General-purpose vision-based extraction utility for split-column historical PDF pages.
Usage: python3 pipeline/ocr/general_vision_extractor.py --img-dir <dir> --out-file <file>
"""
import json
import subprocess
from pathlib import Path
import argparse

def ocr_image(path):
    """
    OCR the given image path using Tesseract.
    """
    res = subprocess.run(["tesseract", str(path), "stdout", "-l", "eng"], 
                         capture_output=True, text=True)
    return res.stdout.strip()

def run_extraction(img_dir, out_file):
    """
    Process all .png files in the image directory and save raw text to JSON.
    """
    entries = []
    img_path = Path(img_dir)
    
    if not img_path.exists():
        print(f"Error: Directory {img_dir} does not exist.")
        return

    # Sort files to ensure page order (assuming page_XXX_left.png/right.png)
    files = sorted(list(img_path.glob("*.png")))
    
    for img in files:
        print(f"Extracting {img.name}...")
        raw = ocr_image(img)
        entries.append({
            "source": img.name,
            "raw": raw
        })
    
    with open(out_file, "w") as f:
        json.dump(entries, f, indent=2)
    print(f"Extraction complete. Saved to {out_file}")

def main():
    parser = argparse.ArgumentParser(description="Vision OCR for historical dictionary pages.")
    parser.add_argument("--img-dir", required=True, help="Directory containing pre-split PNG images.")
    parser.add_argument("--out-file", required=True, help="Path to output JSON file.")
    args = parser.parse_args()
    
    run_extraction(args.img_dir, args.out_file)

if __name__ == "__main__":
    main()
