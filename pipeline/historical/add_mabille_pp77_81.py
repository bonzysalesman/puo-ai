"""Add Mabille PDF pp. 77-81 (Falimèha to Fina), which no batch had read.

Batch 9 stops at p. 76 (Fale) and batch 10 starts at p. 82, so the 109
entries printed in between were missing. historical/mabille/mabille_pp77_81_read.tsv
holds them, read on the images of
sources/pdfs/Mabille_Adolphe_Sesuto_English_Dictionary.pdf, in the format of
the batch 8/9 re-read (fix_mabille_batches_8_9.py):

    entry_id    PDF page    headword    POS as printed    gloss

the printed label, or "=tag" where the book prints none ("ho re X" idioms are
verbs); glosses with the label dropped, sub-forms inline, "(d.)" first.
Misprints are kept as printed ("greater that you", "to loose one's children").

Fina runs over onto p. 82, where batch 10 split its last sub-forms off as
entries of their own (finahana, v. n.; finahanya, v. t.). They are part of the
Fina gloss here and are recorded as removed.

Usage:
  python pipeline/historical/add_mabille_pp77_81.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fix_paroz_pos import _item  # noqa: E402

DATA = "historical/mabille/mabille_pp77_81_read.tsv"
PREFIX = "st_MAB_P77_"
SOURCE = "Mabille, read from the page image, PDF p.{}"
DERIVATION = "Historical Entry (Mabille pp. 77-81)"
REASON = "mabille_pp77_81_fragment"
FRAGMENTS = ["st_MAB_B10_0a6c53b0", "st_MAB_B10_f72b2b74"]  # finahana, finahanya: the end of Fina

_POS = {
    "n.": ("noun", []),
    "v. t.": ("verb", ["transitive"]),
    "v. n.": ("verb", ["intransitive"]),
    "v. r.": ("verb", ["reflexive"]),
    "adv.": ("adverb", []),
}


def load_rows(path=DATA):
    rows = []
    for line in open(path, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        eid, page, headword, pos, gloss = line.rstrip("\n").split("\t")
        rows.append(dict(entry_id=eid, page=int(page), headword=headword, pos=pos, gloss=gloss))
    return rows


def pos_items(label):
    if label.startswith("="):
        return [_item(label[1:], [], None)]
    tag, feats = _POS[label]
    return [_item(tag, feats, label)]


def new_entry(row):
    eid, hw = row["entry_id"], row["headword"]
    return {
        "entry_id": eid,
        "headword_english": "",
        "pos": pos_items(row["pos"]),
        "headword_sesotho": [{"orthographic": hw, "tone_marked": "", "ipa": "", "tone_pattern": ""}],
        "syllables": [hw],
        "morphology": {"root": hw, "noun_class": "unknown", "derivation": DERIVATION},
        "senses": [{"sense_id": f"{eid}_s1", "definition_en": row["gloss"], "sesotho_term": [hw],
                    "gloss_source": SOURCE.format(row["page"])}],
        "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []},
    }


def _sync(e, want):
    """Apply the row's fields over `e`, preserving enrichment-added sense data."""
    changed = False
    for k in ("pos", "headword_sesotho", "syllables"):
        if e.get(k) != want[k]:
            e[k] = want[k]
            changed = True
    if e.setdefault("morphology", {}).get("root") != want["morphology"]["root"] \
            or e["morphology"].get("noun_class") != "unknown":
        e["morphology"]["root"] = want["morphology"]["root"]
        e["morphology"]["noun_class"] = "unknown"
        changed = True
    if len(e.get("senses", [])) != 1 or e["senses"][0].get("sense_id") != want["senses"][0]["sense_id"]:
        e["senses"] = want["senses"]
        changed = True
    else:
        es, ws = e["senses"][0], want["senses"][0]
        for k in ("definition_en", "gloss_source"):
            if es.get(k) != ws[k]:
                es[k] = ws[k]
                changed = True
        terms = es.get("sesotho_term") or []
        if not terms or terms[0] != ws["sesotho_term"][0]:
            es["sesotho_term"] = [ws["sesotho_term"][0]]
            changed = True
    return changed


def apply(lexicon, removed, rows):
    """Return (lexicon, newly_removed, changed ids). Safe to re-run."""
    keep = {r["entry_id"] for r in rows}
    gone = {e["entry_id"] for e in removed}
    out, changed = [], []
    by_id = {}
    for e in lexicon:
        if e["entry_id"].startswith(PREFIX) and e["entry_id"] not in keep:
            continue                                   # a row since dropped from the file
        by_id[e["entry_id"]] = e
    for r in rows:
        want = new_entry(r)
        e = by_id.get(r["entry_id"])
        if e is None:
            if r["entry_id"] in gone:
                continue
            by_id[r["entry_id"]] = want
            changed.append(r["entry_id"])
        elif _sync(e, want):
            changed.append(r["entry_id"])
    stale = [e for e in lexicon if e["entry_id"].startswith(PREFIX) and e["entry_id"] not in keep]
    newly_removed = [dict(e, removed_reason=REASON) for e in lexicon if e["entry_id"] in FRAGMENTS]
    newly_removed += [dict(e, removed_reason=REASON) for e in stale]
    drop = set(FRAGMENTS) | {e["entry_id"] for e in stale}
    out = [e for e in lexicon if e["entry_id"] not in drop]
    present = {e["entry_id"] for e in out}
    out += [by_id[r["entry_id"]] for r in rows if r["entry_id"] in by_id and r["entry_id"] not in present]
    changed += [e["entry_id"] for e in newly_removed]
    return out, newly_removed, changed


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon, removed = load(args.lexicon), load(args.removed)
    n = len(lexicon)
    lexicon, newly_removed, changed = apply(lexicon, removed, load_rows())
    print(f"Lexicon {n} -> {len(lexicon)}; {len(changed)} changes; recorded {len(newly_removed)} as removed.")
    for e in newly_removed:
        print(f"    {e['entry_id']:24} {e['headword_sesotho'][0]['orthographic']!r:14} {e['senses'][0]['definition_en'][:50]}")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    for obj, path in ((lexicon, args.lexicon), (removed + newly_removed, args.removed)):
        shutil.copy2(path, bdir)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon} and {args.removed}.")


if __name__ == "__main__":
    main()
