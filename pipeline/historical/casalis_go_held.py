"""List the Casalis G-O entries still held, with the PDF page each is printed on.

An entry of staged_casalis_[g-o]_final.json is held when it never reached the
lexicon: its ID is not an entry, not in any merged_from, not in
staged_casalis_reread_verified.json, and its (english, sesotho) pair is not an
entry either. Those entries are OCR-garbled ("Hallncination", "ho klietlia")
and wait to be read on the page images.

Each held entry gets pdf_pages: the pages of
sources/pdfs/englishsothovoca00casauoft.pdf whose text layer holds its English
headword or the start of its definition (the staged OCR came from that text).
Where that finds no single page, the pages between its held neighbours are
given instead.

Usage:
  python pipeline/historical/casalis_go_held.py [--out historical/casalis/casalis_go_held.json]
"""
import argparse
import glob
import json
import re

import fitz

PDF = "sources/pdfs/englishsothovoca00casauoft.pdf"
STAGED = "historical/staged/staged_casalis_[g-o]_final.json"
VERIFIED = "historical/staged/staged_casalis_reread_verified.json"
OUT = "historical/casalis/casalis_go_held.json"


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _english(e):
    en = e.get("headword_english")
    return en if isinstance(en, str) else " ".join(en or [])


def held_entries(lexicon, staged, verified_ids):
    ids, merged, keys = set(), set(), set()
    for e in lexicon:
        ids.add(e["entry_id"])
        merged.update(e.get("merged_from") or [])
        for h in e["headword_sesotho"]:
            keys.add((_english(e).lower().strip(), h["orthographic"].lower().strip()))
    out = []
    for x in staged:
        key = (_english(x).lower().strip(), x["headword_sesotho"]["orthographic"].lower().strip())
        if x["entry_id"] in ids | merged | verified_ids or key in keys:
            continue
        out.append(x)
    return out


def locate(held, pages):
    pages = [re.sub(r"\s+", " ", p) for p in pages]
    for x in held:
        en = _english(x)
        d = re.sub(r"\s+", " ", x["senses"][0]["definition"])
        hits = set()
        for probe in (en + ",", en, d[:20], d[:12]):
            if len(probe) < 4:
                continue
            hits = {i + 1 for i, p in enumerate(pages) if probe in p}
            if len(hits) == 1:
                break
        x["pdf_pages"] = sorted(hits)
    for i, x in enumerate(held):
        if len(x["pdf_pages"]) == 1:
            continue
        prev = next((held[j]["pdf_pages"][0] for j in range(i - 1, -1, -1) if len(held[j]["pdf_pages"]) == 1), None)
        nxt = next((held[j]["pdf_pages"][0] for j in range(i + 1, len(held)) if len(held[j]["pdf_pages"]) == 1), None)
        if prev and nxt:
            within = [p for p in x["pdf_pages"] if prev <= p <= nxt]
            x["pdf_pages"] = within if len(within) == 1 else list(range(prev, nxt + 1))
    return held


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--out", default=OUT)
    args = p.parse_args()
    staged = [x for path in sorted(glob.glob(STAGED)) for x in _load(path)]
    verified = {x.get("entry_id") for x in _load(VERIFIED)}
    held = held_entries(_load(args.lexicon), staged, verified)
    held = locate(held, [pg.get_text() for pg in fitz.open(PDF)])
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(held, f, indent=2, ensure_ascii=False)
        f.write("\n")
    one = sum(len(x["pdf_pages"]) == 1 for x in held)
    print(f"{len(held)} held G-O entries; {one} placed on one page; wrote {args.out}.")


if __name__ == "__main__":
    main()
