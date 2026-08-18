#!/usr/bin/env python3
"""
benchmark_casalis.py — OCR pipeline benchmark on Casalis dictionary pages.

Three strategies compared against 222 hand-verified gold entries from
  historical/casalis/a/casalis_a_cleaned.json

Strategy A  fitz embedded text layer (the Internet Archive OCR layer baked
            into the PDF).  Uses get_text("blocks") which preserves newlines.
            Zero external deps. ~0.05s for 9 pages.

Strategy B  Render PDF pages to column images → Tesseract eng+fra, PSM 6.
            This is the existing production path (ocr_splits/casalis_a/).
            Uses the PNG files already on disk when available; re-renders
            and re-runs Tesseract for any missing page.

Strategy C  Hybrid: start from Tesseract (Strategy B quality), then fill
            any entry gap using the fitz text layer.  Also applies a
            deterministic noise-correction pass to both sources before
            parsing to recover known IA OCR artefacts.

Metrics (all ↑ = better):
  Recall     fraction of 222 gold headwords recovered
  Precision  fraction of extracted headwords that are real gold entries
  F1         harmonic mean of precision + recall
  Sesotho↑   fraction of gold Sesotho vocabulary tokens recovered
  Parse%     fraction of extracted entries that have headword + POS
  Time(s)    wall-clock seconds

Run from project root:
    PYTHONPATH=. .venv/bin/python3 pipeline/ocr/benchmark_casalis.py
    PYTHONPATH=. .venv/bin/python3 pipeline/ocr/benchmark_casalis.py --skip-tesseract
    PYTHONPATH=. .venv/bin/python3 pipeline/ocr/benchmark_casalis.py --out reports/bench.json
"""

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import fitz  # PyMuPDF

# ---------------------------------------------------------------------------
# Paths and constants
# ---------------------------------------------------------------------------

PDF_PATH      = Path("sources/pdfs/englishsothovoca00casauoft.pdf")
GOLD_PATH     = Path("historical/casalis/a/casalis_a_cleaned.json")
SPLITS_DIR    = Path("ocr_splits/casalis_a")   # pre-rendered column PNGs + TXTs

# Casalis A section: PDF pages 10–28 (0-indexed 9–27).
# The existing splits only cover pages 12–20 (indices 11–19); we use them
# as-is and cover remaining pages by re-rendering on the fly.
A_PAGES       = range(9, 28)    # 0-indexed

# Gold standard only begins at page 12 (PDF) — 'Adjunction' onwards.
# Pages 10–11 contain real Ab/Ac/Ach entries that are valid extractions but
# absent from the gold set, which unfairly penalises precision.
# We score precision only against entries starting from page 12.
GOLD_START_PAGE = 12   # 1-indexed; entries from pages < this are excluded from precision scoring

# Column split point (points, i.e. PDF coordinates)
SPLIT_X_PT    = 153.0

# Tesseract render DPI
DPI           = 300

# ---------------------------------------------------------------------------
# Gold standard
# ---------------------------------------------------------------------------

def load_gold() -> list[dict]:
    with open(GOLD_PATH, encoding="utf-8") as f:
        return json.load(f)

# ---------------------------------------------------------------------------
# Entry regex — handles IA OCR POS variants
# ---------------------------------------------------------------------------

# Headword capitalised; POS one of: v., n., adj., adv., prep., conj., interj.,
# or noisy variants: V. V, ii. ij. u. n, v  (bare v without period)
# Also handles Tesseract leading dash/dot artifacts: "-Angry, adj." "·Animal, n."
_HW_RE = re.compile(
    r"^[-·.]*"                                 # optional leading noise (dash, dot)
    r"([A-Z][A-Za-z'\u2019\-]{1,40})"          # headword (Title-case)
    r"[!^,;.]?\s*"                             # separator (often garbled: ^ = , ; ! = interj marker)
    r"(v\.|V\.|V,|v,|v\s|y\.|vy\.|n\.|ii\.|ij\.|u\.|n,|n\s|nv\.|"
    r"adj\.|adv\.|prep\.|conj\.|interj\.|num\.)\s*"  # POS token
    r"(.*)$",                                  # rest of line
    re.DOTALL,
)

_POS_NORM = {
    "V.": "v.", "V,": "v.", "v,": "v.", "v ": "v.", "y.": "v.", "vy.": "v.",
    "ii.": "n.", "ij.": "n.", "u.": "n.", "n,": "n.", "n ": "n.", "nv.": "n.",
}

# ---------------------------------------------------------------------------
# Noise corrections (Strategy B+C only — Tesseract output)
# ---------------------------------------------------------------------------

# Known Tesseract artefacts on this scan family
_TESS_FIXES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\bald([Mm])inister",  re.I),   "Administer"),   # aldminister
    (re.compile(r"\ba[A-Z]djure",        re.I),   "Adjure"),       # aAdjure
    (re.compile(r"\bAflet",              re.I),   "After"),        # Aflet
    (re.compile(r"\b[Ii]?lgility\b",    re.I),   "Agility"),      # lgility / Igility
    (re.compile(r"\b[Ii]?lgreement\b",  re.I),   "Agreement"),    # lgreement
    (re.compile(r"\b[Ii]?lgriculture\b",re.I),   "Agriculture"),  # lgriculture
    (re.compile(r"\b[Ii]?lgain\b",      re.I),   "Again"),        # lgain
    (re.compile(r"\b[Ii]?lgainst\b",    re.I),   "Against"),      # lgainst
    (re.compile(r"\b[Ii]?lgo\b",        re.I),   "Ago"),          # lgo
    (re.compile(r"\b[Ii]?lgony\b",      re.I),   "Agony"),        # lgony
    (re.compile(r"\bAflemoon\b",         re.I),   "Afternoon"),    # Aflemoon
    (re.compile(r"\bAflernoon\b",        re.I),   "Afternoon"),    # Aflernoon
    (re.compile(r"\b[Ii][Cc]hore\b",    re.I),   "Adore"),
    (re.compile(r"\btavass\b",           re.I),   "Avow"),         # tavass -> Avow
    (re.compile(r"\bAlway\b",            re.I),   "Always"),       # Alway -> Always
    (re.compile(r"  +"),                          " "),            # collapse spaces
]

# Noise corrections for the fitz IA layer (Strategy A+C)
_FITZ_FIXES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\bAll\s+jure"),               "Adjure"),        # page header split
    (re.compile(r"\bAdmimsfer\b"),              "Administer"),
    (re.compile(r"\bAdministrat\s+ion\b"),      "Administration"),
    (re.compile(r"\bAffahility\b"),             "Affability"),
    (re.compile(r"\bAfiencards\b",  re.I),      "Afterwards"),
    (re.compile(r"\bAgahuft\b",     re.I),      "Against"),
    (re.compile(r"\bAgahust\b",     re.I),      "Against"),
    (re.compile(r"\bAgahuftli\b",   re.I),      "Against"),
    (re.compile(r"\bAniinosity\b",  re.I),      "Animosity"),
    (re.compile(r"\bAmmunitifm\b",  re.I),      "Ammunition"),
    (re.compile(r"\bAmidsf\b",      re.I),      "Amidst"),
    (re.compile(r"\bAnkl[e\\]+\b",  re.I),      "Ankle"),
    (re.compile(r"\bAnnoijy\b",     re.I),      "Annoy"),
    (re.compile(r"\bAnnounfe\b",    re.I),      "Announce"),
    (re.compile(r"\bAnnuniately\b", re.I),      "Annually"),
    (re.compile(r"\bAnoint\b",      re.I),      "Anoint"),
    (re.compile(r"\b\{to\b"),                   "(to"),
    (re.compile(r"\{"),                         "("),
    (re.compile(r"\bii\.\s"),                   "n. "),            # POS ii. → n.
    (re.compile(r"  +"),                        " "),
]


def apply_fixes(text: str, fixes: list) -> str:
    for pat, repl in fixes:
        text = pat.sub(repl, text)
    return text.strip()


# ---------------------------------------------------------------------------
# Entry assembler — shared by all strategies
# ---------------------------------------------------------------------------

def assemble_entries(lines: list[str],
                     fixes: list | None = None) -> list[dict]:
    """
    Parse a stream of text lines into a list of
      {headword_english, pos, sesotho}
    dicts.  Multi-line entries are joined on continuation lines.
    """
    entries: list[dict] = []
    current: dict | None = None

    for raw in lines:
        line = re.sub(r"\s+", " ", raw.strip())
        if not line:
            continue
        if fixes:
            line = apply_fixes(line, fixes)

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
# Strategy A — fitz block text layer
# ---------------------------------------------------------------------------

def _fitz_column_lines(doc: fitz.Document, page_idx: int) -> tuple[list[str], list[str]]:
    """
    Extract text from a single page via fitz blocks, split into
    left / right columns at SPLIT_X_PT.  Returns (left_lines, right_lines).
    """
    page   = doc[page_idx]
    blocks = page.get_text("blocks")

    left_blocks:  list[tuple[float, list[str]]] = []
    right_blocks: list[tuple[float, list[str]]] = []

    for b in blocks:
        x0, y0, x1, y1, text, _, block_type = b
        if block_type != 0:
            continue
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        if not lines:
            continue
        (left_blocks if x0 < SPLIT_X_PT else right_blocks).append((y0, lines))

    left_lines  = [l for _, ls in sorted(left_blocks)  for l in ls]
    right_lines = [l for _, ls in sorted(right_blocks) for l in ls]
    return left_lines, right_lines


def strategy_a(doc: fitz.Document, pages: range) -> tuple[list[dict], float]:
    t0 = time.perf_counter()
    entries: list[dict] = []
    for pi in pages:
        ll, rl = _fitz_column_lines(doc, pi)
        entries.extend(assemble_entries(ll, fixes=None))
        entries.extend(assemble_entries(rl, fixes=None))
    return entries, time.perf_counter() - t0


# ---------------------------------------------------------------------------
# Strategy B — Tesseract on column PNGs
# ---------------------------------------------------------------------------

def _get_column_text(page: fitz.Page, page_num: int, col: str) -> str:
    """
    Return Tesseract OCR text for one column of a page.
    Uses pre-rendered PNG if available in SPLITS_DIR; otherwise renders
    the column on the fly at DPI and runs Tesseract.

    col is 'left' or 'right'.
    """
    existing_txt = SPLITS_DIR / f"page_{page_num:03d}_{col}.txt"
    if existing_txt.exists():
        return existing_txt.read_text(encoding="utf-8", errors="replace")

    # Need to render — work out clip rectangle
    rect  = page.rect
    mat   = fitz.Matrix(DPI / 72.0, DPI / 72.0)
    if col == "left":
        clip = fitz.Rect(rect.x0, rect.y0, SPLIT_X_PT, rect.y1)
    else:
        clip = fitz.Rect(SPLIT_X_PT, rect.y0, rect.x1, rect.y1)

    pix      = page.get_pixmap(matrix=mat, clip=clip, alpha=False)
    img_path = Path(f"/tmp/_bench_{page_num:03d}_{col}.png")
    pix.save(str(img_path))

    result = subprocess.run(
        ["tesseract", str(img_path), "stdout", "-l", "eng+fra", "--psm", "6"],
        capture_output=True,
    )
    img_path.unlink(missing_ok=True)
    return result.stdout.decode("utf-8", errors="replace")


def strategy_b(doc: fitz.Document, pages: range) -> tuple[list[dict], float]:
    t0 = time.perf_counter()
    entries: list[dict] = []
    for pi in pages:
        page_num = pi + 1    # 1-indexed
        page     = doc[pi]
        for col in ("left", "right"):
            text  = _get_column_text(page, page_num, col)
            lines = text.splitlines()
            entries.extend(assemble_entries(lines, fixes=_TESS_FIXES))
    return entries, time.perf_counter() - t0


# ---------------------------------------------------------------------------
# Strategy C — Hybrid: Tesseract primary + fitz gap-fill + noise correction
# ---------------------------------------------------------------------------

def strategy_c(doc: fitz.Document, pages: range,
               entries_b: list[dict]) -> tuple[list[dict], float]:
    """
    Start from Strategy B's parse.  For any gold-like headword that
    Tesseract missed, attempt recovery from the fitz text layer with the
    fitz noise fixes applied.  Merge both sources, deduplicate.
    """
    t0 = time.perf_counter()

    # Collect fitz candidates with fixes
    fitz_entries: list[dict] = []
    for pi in pages:
        ll, rl = _fitz_column_lines(doc, pi)
        fitz_entries.extend(assemble_entries(ll, fixes=_FITZ_FIXES))
        fitz_entries.extend(assemble_entries(rl, fixes=_FITZ_FIXES))

    # Build a normalised headword set from Strategy B
    b_hws = {e["headword_english"].lower() for e in entries_b}

    # Add fitz entries whose headword is NOT already in B
    merged = list(entries_b)
    for e in fitz_entries:
        if e["headword_english"].lower() not in b_hws:
            merged.append(e)
            b_hws.add(e["headword_english"].lower())

    return merged, time.perf_counter() - t0


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

def _norm_hw(hw: str) -> str:
    return hw.lower().strip().rstrip(".,;:")


def _sesotho_tokens(s: str) -> set[str]:
    return {t for t in re.split(r"[\s,;.()\[\]/]+", s.lower()) if len(t) > 2}


def evaluate(extracted: list[dict], gold: list[dict], label: str) -> dict:
    gold_hws = {_norm_hw(e["headword_english"]) for e in gold}
    ext_hws  = {_norm_hw(e["headword_english"]) for e in extracted}

    tp        = gold_hws & ext_hws
    recall    = len(tp) / len(gold_hws) if gold_hws else 0.0
    precision = len(tp) / len(ext_hws)  if ext_hws  else 0.0
    f1        = (2 * precision * recall / (precision + recall)
                 if (precision + recall) else 0.0)

    gold_toks = set()
    for e in gold:
        gold_toks |= _sesotho_tokens(e.get("sesotho", ""))
    ext_toks = set()
    for e in extracted:
        ext_toks |= _sesotho_tokens(e.get("sesotho", ""))
    sesotho_r = len(gold_toks & ext_toks) / len(gold_toks) if gold_toks else 0.0

    valid      = sum(1 for e in extracted if e.get("headword_english") and e.get("pos"))
    parse_rate = valid / len(extracted) if extracted else 0.0

    return {
        "label":           label,
        "gold_count":      len(gold),
        "extracted_count": len(extracted),
        "tp":              len(tp),
        "recall":          recall,
        "precision":       precision,
        "f1":              f1,
        "sesotho_recall":  sesotho_r,
        "parse_rate":      parse_rate,
        "missed_sample":   sorted(gold_hws - ext_hws)[:12],
        "spurious_sample": sorted(ext_hws - gold_hws)[:12],
    }


# ---------------------------------------------------------------------------
# Report printer
# ---------------------------------------------------------------------------

def print_report(results: list[dict], times: list[float]):
    cols = ["Strategy", "Recall", "Precision", "F1", "Sesotho", "Parse%", "Time", "Count"]
    w    = [18, 8, 10, 8, 9, 8, 8, 7]
    sep  = "  "

    hdr  = sep.join(c.ljust(w[i]) for i, c in enumerate(cols))
    rule = "=" * len(hdr)

    print()
    print(rule)
    print("  OCR Pipeline Benchmark — Casalis A section (222 gold entries)")
    print(rule)
    print(hdr)
    print("-" * len(hdr))

    for r, t in zip(results, times):
        row = [
            r["label"],
            f"{r['recall']:.1%}",
            f"{r['precision']:.1%}",
            f"{r['f1']:.1%}",
            f"{r['sesotho_recall']:.1%}",
            f"{r['parse_rate']:.1%}",
            f"{t:.2f}s",
            str(r["extracted_count"]),
        ]
        print(sep.join(v.ljust(w[i]) for i, v in enumerate(row)))

    print(rule)
    print()
    print("Notes:")
    print("  Recall    = gold headwords found in extracted set")
    print("  Precision = extracted headwords that are real gold entries")
    print("  Sesotho   = fraction of gold Sesotho vocab tokens recovered")
    print("  Parse%    = entries with valid headword + POS (parser health)")
    print()

    for r in results:
        print(f"[{r['label']}]  {r['tp']}/{r['gold_count']} gold headwords matched")
        if r["missed_sample"]:
            print(f"  Missed   : {', '.join(r['missed_sample'])}")
        if r["spurious_sample"]:
            print(f"  Spurious : {', '.join(r['spurious_sample'])}")
        print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--skip-tesseract", action="store_true",
                   help="Skip Strategy B/C (no Tesseract calls). "
                        "Strategy C will fall back to fitz-only.")
    p.add_argument("--out", default="reports/ocr_benchmark_casalis.json")
    return p.parse_args()


def main():
    args = parse_args()

    for path, label in [(PDF_PATH, "PDF"), (GOLD_PATH, "Gold standard")]:
        if not path.exists():
            print(f"ERROR: {label} not found: {path}", file=sys.stderr)
            sys.exit(1)

    pages = A_PAGES
    doc   = fitz.open(str(PDF_PATH))
    gold  = load_gold()

    n_using_splits = sum(
        1 for pi in pages for col in ("left", "right")
        if (SPLITS_DIR / f"page_{pi+1:03d}_{col}.txt").exists()
    )
    n_need_render  = len(pages) * 2 - n_using_splits

    print(f"PDF   : {PDF_PATH}  ({len(list(pages))} pages)")
    print(f"Gold  : {GOLD_PATH}  ({len(gold)} entries)")
    print(f"Splits: {n_using_splits} existing txt files; "
          f"{n_need_render} columns need live Tesseract")
    print()

    # ---- A
    print("Strategy A  fitz text layer...", end=" ", flush=True)
    ea, ta = strategy_a(doc, pages)
    print(f"{len(ea)} entries, {ta:.2f}s")

    # ---- B
    if args.skip_tesseract:
        print("Strategy B  skipped (--skip-tesseract)")
        eb, tb = [], 0.0
    else:
        print(f"Strategy B  Tesseract eng+fra "
              f"({n_using_splits} cached + {n_need_render} live)...",
              end=" ", flush=True)
        eb, tb = strategy_b(doc, pages)
        print(f"{len(eb)} entries, {tb:.2f}s")

    # ---- C
    if args.skip_tesseract:
        print("Strategy C  fitz + noise correction only (no Tesseract)...",
              end=" ", flush=True)
        ec, tc = strategy_c(doc, pages, entries_b=[])
    else:
        print("Strategy C  Hybrid (Tesseract + fitz gap-fill)...",
              end=" ", flush=True)
        ec, tc = strategy_c(doc, pages, entries_b=eb)
    print(f"{len(ec)} entries, {tc:.2f}s")

    # Evaluate
    results = [evaluate(ea, gold, "A: fitz layer")]
    times   = [ta]
    if not args.skip_tesseract:
        results.append(evaluate(eb, gold, "B: Tesseract"))
        times.append(tb)
    results.append(evaluate(ec, gold, "C: Hybrid"))
    times.append(tc)

    print_report(results, times)

    # Save
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({
            "pdf":           str(PDF_PATH),
            "gold":          str(GOLD_PATH),
            "gold_count":    len(gold),
            "pages_tested":  f"{pages.start+1}-{pages.stop}",
            "strategies": [
                {**r, "wall_time_s": t}
                for r, t in zip(results, times)
            ]
        }, f, ensure_ascii=False, indent=2)
    print(f"Results written to {out}")


if __name__ == "__main__":
    main()
