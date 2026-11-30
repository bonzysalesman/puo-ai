"""Re-OCR the Jacottet (1906) vocabulary by column and group lines by indentation.

The vocabulary is printed in two columns. Each entry starts at the column margin
and its wrapped gloss lines are indented, e.g.

    lehata (3) mahata, liar, decei-
               ver

This renders each page at 5x, splits it at the column gutter, runs Tesseract
(eng+fra, TSV output for word positions) and joins indented lines onto the
entry above. The result is independent evidence for which lines belong to which
entry, used by repair_jacottet_fragments.py --verify-with.

Source: Internet Archive "practicalmethodt00jacorich" (public domain). In this
copy the noun pages are PDF pp. 218-230 (book pp. 198-210) and the verb pages
PDF pp. 231-245 (book pp. 211-225).

Usage:
  python pipeline/historical/ocr_jacottet_columns.py [--pdf FILE] [--out FILE]
  python pipeline/historical/ocr_jacottet_columns.py --verbs
"""
import argparse
import collections
import csv
import io
import json
import subprocess
import tempfile
from pathlib import Path

import fitz  # PyMuPDF
import numpy as np
from PIL import Image

PDF = "sources/new_ingest/Edouard_Jacottet_A_Practical_Method_to_Learn_Sesuto.pdf"
NOUN_PAGES = range(218, 231)
VERB_PAGES = range(231, 246)
PDF_OFFSET = 17 + 3  # this scan has 3 more leading pages than the one first used
HEADER_BOTTOM = 240  # px at 5x: the "— 208 —" page number sits above this
INDENT = 40          # px past the column margin that marks a continuation line


def columns(page):
    pix = page.get_pixmap(matrix=fitz.Matrix(5, 5), colorspace=fitz.csGRAY)
    im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    ink = (np.asarray(im) < 128).sum(0)
    lo, hi = int(im.width * 0.4), int(im.width * 0.6)
    gap = lo + int(np.argmin(np.convolve(ink[lo:hi], np.ones(15), "same")))
    return [("L", im.crop((0, 0, gap, im.height))), ("R", im.crop((gap, 0, im.width, im.height)))]


def ocr_lines(im):
    """[(left_x, text)] for each OCR line below the page header."""
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        im.save(f.name)
        tsv = subprocess.run(["tesseract", f.name, "-", "-l", "eng+fra", "--psm", "6", "tsv"],
                             capture_output=True, text=True, check=True).stdout
    lines = collections.OrderedDict()
    for r in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] == "5" and r["text"].strip():
            lines.setdefault((r["block_num"], r["par_num"], r["line_num"]), []).append(
                (int(r["left"]), int(r["top"]), r["text"]))
    return [(min(w[0] for w in ws), " ".join(w[2] for w in ws)) for ws in lines.values()
            if min(w[1] for w in ws) > HEADER_BOTTOM]


def group(lines, page, side, out):
    if not lines:
        return
    margin = sorted(x for x, _ in lines)[len(lines) // 10]
    for x, text in lines:
        if x > margin + INDENT and out:
            out[-1]["text"] += " " + text
            out[-1]["continuation_lines"].append(text)
        else:
            out.append({"pdf_page": page, "book_page": page - PDF_OFFSET, "column": side,
                        "text": text, "continuation_lines": []})


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pdf", default=PDF)
    p.add_argument("--out")
    p.add_argument("--verbs", action="store_true", help="OCR the verb pages instead of the noun pages")
    args = p.parse_args()
    kind = "verbs" if args.verbs else "nouns"
    args.out = args.out or f"historical/jacottet/jacottet_{kind}_column_ocr.json"
    doc, out = fitz.open(args.pdf), []
    for n in (VERB_PAGES if args.verbs else NOUN_PAGES):
        for side, im in columns(doc[n - 1]):
            group(ocr_lines(im), n, side, out)
    Path(args.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(out)} entries ({sum(bool(e['continuation_lines']) for e in out)} with "
          f"continuation lines) -> {args.out}")


if __name__ == "__main__":
    main()
