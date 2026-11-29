#!/usr/bin/env python3
"""
casalis_extractor.py — Hybrid Casalis dictionary extractor for any letter section.

Two input modes:
  --mode vision   Parse raw vision blobs from historical/casalis/<letter>/casalis_<letter>_raw_vision.json
                  (used for Casalis G which already has cleaned LLM-extracted text)

  --mode hybrid   Full hybrid pipeline: render PDF columns → Tesseract eng+fra → gap-fill
                  from fitz text layer. Used for letters H–Z.
                  Saves column PNGs + TXTs to ocr_splits/casalis_<letter>/

Output is staged to historical/staged/staged_casalis_<letter>_final.json in the
same schema used by staged_casalis_a_final.json (compatible with inject_historical_entries.py).

Usage:
    # Parse G from existing vision blobs
    PYTHONPATH=. .venv/bin/python3 pipeline/ocr/casalis_extractor.py --letter G --mode vision

    # Extract H from PDF (pages 101-115)
    PYTHONPATH=. .venv/bin/python3 pipeline/ocr/casalis_extractor.py --letter H --start-page 101 --end-page 115

    # Dry-run to see counts without writing
    PYTHONPATH=. .venv/bin/python3 pipeline/ocr/casalis_extractor.py --letter H --start-page 101 --end-page 115 --dry-run

    # List known letter page ranges
    PYTHONPATH=. .venv/bin/python3 pipeline/ocr/casalis_extractor.py --list-ranges
"""

import argparse
import json
import re
import subprocess
import sys
import uuid
from pathlib import Path

import fitz  # PyMuPDF
from pipeline.ocr.base_extractor import BaseExtractor

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

PDF_PATH   = Path("sources/pdfs/englishsothovoca00casauoft.pdf")
STAGED_DIR = Path("historical/staged")
SPLITS_DIR = Path("ocr_splits")
CASALIS_DIR = Path("historical/casalis")

# ---------------------------------------------------------------------------
# Known page ranges (1-indexed PDF pages) for each letter section.
# Derived from content analysis run 2026-08-18.
# ---------------------------------------------------------------------------

LETTER_PAGES: dict[str, tuple[int, int]] = {
    "A": (10,  19),
    "B": (20,  31),
    "C": (32,  52),
    "D": (53,  70),
    "E": (71,  80),
    "F": (81,  92),
    "G": (93, 100),
    "H": (101, 113),
    "I": (114, 127),
    "J": (128, 130),
    "K": (131, 132),
    "L": (133, 144),
    "M": (145, 160),
    "N": (161, 166),
    "O": (167, 175),
    "P": (176, 214),
    "Q": (215, 219),
    "R": (220, 239),
    "S": (240, 291),
    "T": (292, 312),
    "U": (313, 320),
    "V": (321, 327),
    "W": (328, 342),
    "Y": (343, 343),
    "Z": (344, 344),
}

# ---------------------------------------------------------------------------
# Entry regex — handles all POS variants seen across Casalis sources
# ---------------------------------------------------------------------------

_HW_RE = re.compile(
    r"^[-·.(]*"
    r"([A-Z][A-Za-z'\u2019\-]{1,40})"          # headword
    r"[!^,;.]?\s*"                              # separator
    r"(v\.|V\.|V,|v,|v\s|y\.|vy\.|vn\.|wv\.|Vv\.|"
     r"n\.|ii\.|ij\.|u\.|un\.|nu\.|nv\.|n,|n\s|o\.|"
     r"adj\.|adv\.|prep\.|conj\.|interj\.|num\.)\s*"
    r"(.*)$",
    re.DOTALL,
)

_POS_NORM: dict[str, str] = {
    "V.": "v.", "V,": "v.", "v,": "v.", "v ": "v.",
    "y.": "v.", "vy.": "v.", "vn.": "v.", "wv.": "v.", "Vv.": "v.",
    "ii.": "n.", "ij.": "n.", "u.": "n.", "un.": "n.",
    "nu.": "n.", "nv.": "n.", "n,": "n.", "n ": "n.", "o.": "n.",
}

# POS token → canonical full name (for schema)
_POS_FULL: dict[str, str] = {
    "v.": "verb", "n.": "noun", "adj.": "adjective", "adv.": "adverb",
    "prep.": "preposition", "conj.": "conjunction",
    "interj.": "interjection", "num.": "numeral",
}

# ---------------------------------------------------------------------------
# Noise fixes (applied before parsing)
# ---------------------------------------------------------------------------

# Fixes that apply to all sources
_COMMON_FIXES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"  +"),                           " "),
    (re.compile(r"\b1([aeiou])", re.I),            r"l\1"),   # 1a → la
    (re.compile(r"([aeiou])1\b", re.I),            r"\1l"),   # a1 → al
    (re.compile(r"\brn\b"),                        "m"),
]

# Fixes specific to fitz embedded text layer
_FITZ_FIXES: list[tuple[re.Pattern, str]] = _COMMON_FIXES + [
    (re.compile(r"\b\{to\b"),                      "(to"),
    (re.compile(r"\{"),                            "("),
    (re.compile(r"\bii\.\s"),                      "n. "),
]

# Fixes specific to Tesseract output
_TESS_FIXES: list[tuple[re.Pattern, str]] = _COMMON_FIXES + [
    (re.compile(r"\bald([Mm])inister", re.I),      "Administer"),
    (re.compile(r"\ba[A-Z]djure",      re.I),      "Adjure"),
    (re.compile(r"\bAlway\b",          re.I),      "Always"),
    (re.compile(r"\b[Ii]?lgreement\b", re.I),      "Agreement"),
    (re.compile(r"\b[Ii]?lgain\b",     re.I),      "Again"),
    (re.compile(r"\b[Ii]?lgainst\b",   re.I),      "Against"),
    (re.compile(r"\bAflernoon\b",      re.I),      "Afternoon"),
    (re.compile(r"\bAflemoon\b",       re.I),      "Afternoon"),
]

# Fixes for vision blob lines
_VISION_FIXES: list[tuple[re.Pattern, str]] = _COMMON_FIXES + [
    (re.compile(r"^\(([A-Z])", re.M),      r"\1"),       # (Gag → Gag
    (re.compile(r"\\"),                     ""),          # stray backslashes
    (re.compile(r"\b([A-Z][a-z]+)\s*,\s*,"),r"\1,"),     # double comma
    # Known OCR headword garbles
    (re.compile(r"\bGane\b"),               "Game"),      # Gane → Game
    (re.compile(r"\bGiacivus\b"),           "Gracious"),
    (re.compile(r"\bGracivus\b"),           "Gracious"),
    (re.compile(r"\bGiarge\b"),             "Garage"),
    (re.compile(r"\bGirage\b"),             "Garage"),
    (re.compile(r"\bGiang\b"),              "Gang"),
    (re.compile(r"\bGorern\b"),             "Govern"),
    (re.compile(r"\bGoodall\b"),            "Goodwill"),
    (re.compile(r"\bGireatness\b"),         "Greatness"),
    (re.compile(r"\bGra\b"),                "Gra"),       # keep prefix for regex
    # POS fixes
    (re.compile(r",\s*o\."),               ", n."),       # Grain, o. → Grain, n.
    (re.compile(r"\.\s*1\."),              ". n."),       # Goodness. 1. → n.
    (re.compile(r"\bGoopryk\b.*"),         "Goodbye, interj. sala hantle."),  # reconstruct
]


def _apply(text: str, fixes: list) -> str:
    for pat, repl in fixes:
        text = pat.sub(repl, text)
    return text.strip()


# ---------------------------------------------------------------------------
# Entry assembler
# ---------------------------------------------------------------------------

def assemble_entries(lines: list[str],
                     fixes: list | None = None) -> list[dict]:
    """
    Parse a list of text lines into raw entry dicts
      {headword_english, pos_raw, sesotho_raw}
    Multi-line entries are joined on continuation lines.
    """
    entries: list[dict] = []
    current: dict | None = None

    for raw in lines:
        line = re.sub(r"\s+", " ", raw.strip())
        if not line:
            continue
        if fixes:
            line = _apply(line, fixes)

        m = _HW_RE.match(line)
        if m:
            if current:
                entries.append(current)
            hw      = m.group(1).strip()
            pos_raw = m.group(2).strip()
            pos     = _POS_NORM.get(pos_raw, pos_raw)
            sesotho = m.group(3).strip()
            current = {"headword_english": hw, "pos": pos, "sesotho": sesotho}
        elif current is not None:
            sep = "" if current["sesotho"].endswith("-") else " "
            current["sesotho"] = (current["sesotho"] + sep + line).strip()

    if current:
        entries.append(current)
    return entries


# ---------------------------------------------------------------------------
# Schema builder — converts raw entry dict to lexicon-compatible schema
# ---------------------------------------------------------------------------

def _make_entry(raw: dict, letter: str, source_tag: str) -> dict:
    hw_en  = raw["headword_english"]
    pos    = raw["pos"]
    sesotho = raw["sesotho"]

    # Clean hyphen-break artifacts in sesotho
    sesotho = re.sub(r"-\s+", "", sesotho)
    sesotho = re.sub(r"\s+", " ", sesotho).strip()

    entry_id = "st_CAS_%s_%s" % (letter.upper(), uuid.uuid4().hex[:8])

    return {
        "entry_id":       entry_id,
        "headword_english": [hw_en],
        "pos":            [_POS_FULL.get(pos, pos.rstrip("."))],
        "headword_sesotho": {
            "orthographic": sesotho.split(";")[0].split(",")[0].strip(),
        },
        "senses": [{
            "definition": sesotho,
            "usage_examples": [],
        }],
        "source":  source_tag,
        "derivation": "Historical Entry (Casalis 1876)",
    }


def to_staged(raw_entries: list[dict], letter: str,
              source_tag: str) -> list[dict]:
    """Deduplicate by headword and convert to staged schema."""
    seen: set[str] = set()
    staged: list[dict] = []
    for r in raw_entries:
        key = r["headword_english"].lower()
        if not key or key in seen:
            continue
        seen.add(key)
        staged.append(_make_entry(r, letter, source_tag))
    return staged


# ---------------------------------------------------------------------------
# Mode: vision blobs
# ---------------------------------------------------------------------------

def extract_from_vision(letter: str) -> list[dict]:
    """
    Parse raw vision blobs from historical/casalis/<letter>/casalis_<letter>_raw_vision.json
    """
    blob_path = CASALIS_DIR / letter.lower() / ("casalis_%s_raw_vision.json" % letter.lower())
    if not blob_path.exists():
        print("ERROR: vision blob not found: %s" % blob_path, file=sys.stderr)
        sys.exit(1)

    with open(blob_path, encoding="utf-8") as f:
        blobs = json.load(f)

    all_lines: list[str] = []
    for blob in blobs:
        raw = blob.get("raw", "")
        all_lines.extend(raw.split("\n"))

    raw_entries = assemble_entries(all_lines, fixes=_VISION_FIXES)
    # Filter to target letter only
    raw_entries = [e for e in raw_entries
                   if e["headword_english"]
                   and e["headword_english"][0].upper() == letter.upper()]
    return raw_entries


# ---------------------------------------------------------------------------
# Mode: hybrid (Tesseract + fitz gap-fill)
# ---------------------------------------------------------------------------

SPLIT_X_PT = 153.0
DPI        = 300


def _fitz_lines(doc: fitz.Document, page_idx: int) -> tuple[list[str], list[str]]:
    """Extract text lines from a page via fitz blocks, split by column."""
    blocks = doc[page_idx].get_text("blocks")
    left_blocks:  list[tuple[float, list[str]]] = []
    right_blocks: list[tuple[float, list[str]]] = []

    for b in blocks:
        x0, y0, x1, y1, text, _, btype = b
        if btype != 0:
            continue
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        if not lines:
            continue
        (left_blocks if x0 < SPLIT_X_PT else right_blocks).append((y0, lines))

    left  = [l for _, ls in sorted(left_blocks)  for l in ls]
    right = [l for _, ls in sorted(right_blocks) for l in ls]
    return left, right


def _tess_text(page: fitz.Page, page_num: int, col: str,
               splits_dir: Path) -> str:
    """Return Tesseract text for one column; use cached .txt if present."""
    cached = splits_dir / ("page_%03d_%s.txt" % (page_num, col))
    if cached.exists() and cached.stat().st_size > 0:
        return cached.read_text(encoding="utf-8", errors="replace")

    # Ensure splits directory exists early
    splits_dir.mkdir(parents=True, exist_ok=True)

    rect = page.rect
    mat  = fitz.Matrix(DPI / 72.0, DPI / 72.0)
    clip = (fitz.Rect(rect.x0, rect.y0, SPLIT_X_PT, rect.y1)
            if col == "left"
            else fitz.Rect(SPLIT_X_PT, rect.y0, rect.x1, rect.y1))

    pix      = page.get_pixmap(matrix=mat, clip=clip, alpha=False)
    img_path = splits_dir / ("page_%03d_%s.png" % (page_num, col))
    pix.save(str(img_path))

    result = subprocess.run(
        ["tesseract", str(img_path), "stdout", "-l", "eng+fra", "--psm", "6"],
        capture_output=True,
    )
    text = result.stdout.decode("utf-8", errors="replace")

    # Cache it for re-runs (only if Tesseract produced output)
    splits_dir.mkdir(parents=True, exist_ok=True)
    if text.strip():
        cached.write_text(text, encoding="utf-8")

    return text


class CasalisExtractor(BaseExtractor):
    def __init__(self, letter: str, start_page: int, end_page: int):
        self.letter = letter.upper()
        self.start_page = start_page
        self.end_page = end_page
        self.doc = fitz.open(str(PDF_PATH))
        self.splits_dir = SPLITS_DIR / ("casalis_%s" % self.letter.lower())

    def extract(self, page_num: int) -> list[dict]:
        """Extract entries from a single page using hybrid approach."""
        pi = page_num - 1
        page = self.doc[pi]

        all_tess: list[dict] = []
        all_fitz: list[dict] = []

        # --- Tesseract pass ---
        for col in ("left", "right"):
            text = _tess_text(page, page_num, col, self.splits_dir)
            lines = text.splitlines()
            all_tess.extend(assemble_entries(lines, fixes=_TESS_FIXES))

        # --- fitz pass ---
        ll, rl = _fitz_lines(self.doc, pi)
        all_fitz.extend(assemble_entries(ll, fixes=_FITZ_FIXES))
        all_fitz.extend(assemble_entries(rl, fixes=_FITZ_FIXES))

        # --- Gap-fill ---
        tess_hws = {e["headword_english"].lower() for e in all_tess}
        merged   = list(all_tess)
        for e in all_fitz:
            if e["headword_english"].lower() not in tess_hws:
                merged.append(e)
                tess_hws.add(e["headword_english"].lower())

        # Filter to target letter
        return [e for e in merged
                if e["headword_english"]
                and e["headword_english"][0].upper() == self.letter]

    def get_all_entries(self) -> list[dict]:
        """Extract entries from all assigned pages."""
        all_entries: list[dict] = []
        for page_num in range(self.start_page, self.end_page + 1):
            all_entries.extend(self.extract(page_num))
        return all_entries


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args():
    p = argparse.ArgumentParser(
        description="Extract and stage a Casalis dictionary letter section.")
    p.add_argument("--letter", help="Letter to extract (A-Z)")
    p.add_argument("--mode", choices=["vision", "hybrid"], default="hybrid",
                   help="'vision' = parse existing raw blobs; 'hybrid' = PDF+Tesseract")
    p.add_argument("--start-page", type=int, default=None,
                   help="First PDF page (1-indexed). Uses LETTER_PAGES default if omitted.")
    p.add_argument("--end-page", type=int, default=None,
                   help="Last PDF page (1-indexed). Uses LETTER_PAGES default if omitted.")
    p.add_argument("--dry-run", action="store_true",
                   help="Print counts and sample; do not write output file.")
    p.add_argument("--verbose", action="store_true")
    p.add_argument("--list-ranges", action="store_true",
                   help="Print known page ranges and exit.")
    return p.parse_args()


def main():
    args = parse_args()

    if args.list_ranges:
        print("Known Casalis letter page ranges:")
        for lt in sorted(LETTER_PAGES):
            s, e = LETTER_PAGES[lt]
            staged = STAGED_DIR / ("staged_casalis_%s_final.json" % lt.lower())
            status = "DONE" if staged.exists() else "TODO"
            print("  %s  pages %3d-%3d  (%2dpp)  [%s]" % (lt, s, e, e - s + 1, status))
        return

    if not args.letter:
        print("ERROR: --letter is required", file=sys.stderr)
        sys.exit(1)

    letter = args.letter.upper()
    mode   = args.mode

    # Extract
    if mode == "vision":
        print("[%s] Extracting from vision blobs..." % letter)
        raw_entries = extract_from_vision(letter)
        source_tag  = "casalis_1876_vision"
    else:
        # Resolve page range
        if letter not in LETTER_PAGES and (args.start_page is None or args.end_page is None):
            print("ERROR: --start-page and --end-page required for unknown letter %s" % letter,
                  file=sys.stderr)
            sys.exit(1)
        defaults = LETTER_PAGES.get(letter, (args.start_page, args.end_page))
        start    = args.start_page or defaults[0]
        end      = args.end_page   or defaults[1]

        print("[%s] Hybrid extraction: pages %d-%d..." % (letter, start, end))
        extractor = CasalisExtractor(letter, start, end)
        raw_entries = extractor.get_all_entries()
        source_tag  = "casalis_1876"

    staged = to_staged(raw_entries, letter, source_tag)

    print("  Raw entries parsed : %d" % len(raw_entries))
    print("  After dedup        : %d" % len(staged))
    print()
    if staged:
        print("  Sample (first 5):")
        for e in staged[:5]:
            print("    %-22s  %s  ->  %s" % (
                e["headword_english"][0],
                e["pos"][0],
                e["headword_sesotho"]["orthographic"][:40],
            ))

    if args.dry_run:
        print("\n[dry-run] Not writing output.")
        return

    # Write staged file
    out_path = STAGED_DIR / ("staged_casalis_%s_final.json" % letter.lower())
    STAGED_DIR.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(staged, f, ensure_ascii=False, indent=2)
    print("\nWrote %d entries -> %s" % (len(staged), out_path))


if __name__ == "__main__":
    main()
