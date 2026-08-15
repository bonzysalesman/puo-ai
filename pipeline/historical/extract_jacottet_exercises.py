#!/usr/bin/env python3
"""
extract_jacottet_exercises.py
Extract bilingual Sesotho-English sentence pairs from the 44 lesson exercises.

Each lesson ends with EXERCISE N (a Sesotho paragraph) followed immediately
by its English translation paragraph on the same or next page.

PDF_OFFSET = 17  (book_page = pdf_page - PDF_OFFSET)
Lessons span PDF pp. 27-212 (book pp. 10-195).

Output: historical/jacottet/jacottet_exercises.json
[{"lesson": N, "sesotho": "...", "english": "..."}, ...]

Run from project root:
  /usr/bin/python3 pipeline/historical/extract_jacottet_exercises.py
"""

import argparse
import json
import re
import sys
from pathlib import Path

import fitz

PDF_OFFSET    = 17
LESSON_PAGES  = list(range(27, 213))   # PDF pp. 27-212 inclusive
SOURCE_TAG    = "jacottet_1906"

_EXERCISE_RE = re.compile(r'EXERCISE\s+(\d+)', re.IGNORECASE)
_VOCAB_RE    = re.compile(r'VOCABULARY\s+\d+', re.IGNORECASE)

# Heuristics to distinguish Sesotho from English text
_ENGLISH_START = re.compile(
    r'^(I |The |He |She |We |You |They |My |His |Her |A |An |Do |Does )',
    re.IGNORECASE,
)
_SESOTHO_START = re.compile(
    r'^(Ke |Ba |Re |O |Mo |Le |Ho |Ka |Ha |Oa |Ua |Ea |Ra |La |Na |Ngoana|Banna|Morena)',
    re.IGNORECASE,
)


def _clean(text: str) -> str:
    text = re.sub(r'\s+', ' ', text)
    # Remove stray page numbers at start
    text = re.sub(r'^\d{1,3}\s*', '', text)
    return text.strip()


def extract_exercises(doc, pdf_pages: list[int]) -> list[dict]:
    exercises: list[dict] = []
    seen_lessons: set[int] = set()

    # Track state across pages for exercises that span a page break
    pending: dict | None = None  # {"lesson": N, "sesotho": "...", "page": N}

    for pdf_page_num in pdf_pages:
        page      = doc[pdf_page_num - 1]
        book_page = pdf_page_num - PDF_OFFSET
        text      = page.get_text("text", sort=True)

        # If there's a pending incomplete exercise, try to grab English from this page
        if pending:
            # Find content before any VOCABULARY or EXERCISE header on this page
            stop = len(text)
            for marker in [_EXERCISE_RE.search(text), _VOCAB_RE.search(text)]:
                if marker and marker.start() < stop:
                    stop = marker.start()
            fragment = _clean(text[:stop])
            if fragment:
                pending["english"] = fragment
            exercises.append({
                "lesson":     pending["lesson"],
                "sesotho":    pending["sesotho"],
                "english":    pending.get("english", ""),
                "source":     SOURCE_TAG,
                "_book_page": pending["page"],
            })
            seen_lessons.add(pending["lesson"])
            pending = None

        # Split the page at VOCABULARY header (exercises come after vocab on most pages)
        vocab_match = _VOCAB_RE.search(text)
        if vocab_match:
            text = text[vocab_match.end():]

        # Find EXERCISE header(s) on this page (usually one, occasionally two)
        for ex_match in _EXERCISE_RE.finditer(text):
            lesson_num = int(ex_match.group(1))
            if lesson_num in seen_lessons:
                continue

            after = text[ex_match.end():]

            # Strip leading whitespace / page numbers
            after = re.sub(r'^\s*\d{0,3}\s*', '', after).strip()

            # Split into paragraphs at blank lines
            paragraphs = [
                _clean(p)
                for p in re.split(r'\n{2,}', after)
                if _clean(p)
            ]

            if not paragraphs:
                continue

            sesotho_para = paragraphs[0]
            english_para = paragraphs[1] if len(paragraphs) >= 2 else ""

            # Swap if heuristic says first paragraph is English
            if (english_para
                    and _ENGLISH_START.match(sesotho_para)
                    and not _SESOTHO_START.match(sesotho_para)):
                sesotho_para, english_para = english_para, sesotho_para

            if not english_para:
                # Exercise spans a page break — save as pending
                pending = {
                    "lesson":  lesson_num,
                    "sesotho": sesotho_para,
                    "page":    book_page,
                }
                continue

            exercises.append({
                "lesson":     lesson_num,
                "sesotho":    sesotho_para,
                "english":    english_para,
                "source":     SOURCE_TAG,
                "_book_page": book_page,
            })
            seen_lessons.add(lesson_num)

    # Flush any remaining pending entry
    if pending:
        exercises.append({
            "lesson":     pending["lesson"],
            "sesotho":    pending["sesotho"],
            "english":    pending.get("english", ""),
            "source":     SOURCE_TAG,
            "_book_page": pending["page"],
        })

    exercises.sort(key=lambda e: e["lesson"])
    return exercises


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--pdf",
        default="sources/new_ingest/Edouard_Jacottet_A_Practical_Method_to_Learn_Sesuto.pdf",
    )
    ap.add_argument("--output", default="historical/jacottet/jacottet_exercises.json")
    args = ap.parse_args()

    pdf_path = Path(args.pdf)
    if not pdf_path.exists():
        print(f"ERROR: PDF not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    doc = fitz.open(str(pdf_path))
    print(f"Opened: {pdf_path.name}  ({doc.page_count} pages)")

    exercises = extract_exercises(doc, LESSON_PAGES)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(exercises, f, indent=2, ensure_ascii=False)

    print(f"Extracted {len(exercises)} exercise blocks → {out_path}")
    missing = [n for n in range(1, 45) if n not in {e["lesson"] for e in exercises}]
    if missing:
        print(f"Missing lessons: {missing}")
    print("\nPreview:")
    for ex in exercises[:3]:
        print(f"  Lesson {ex['lesson']:2d}: {ex['sesotho'][:70]}...")
        print(f"          {ex['english'][:70]}...")


if __name__ == "__main__":
    main()
