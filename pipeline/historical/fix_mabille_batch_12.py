"""Replace Mabille batch 12 (pages 92-96, Haramorao to Hōjana) with a reading of the page images.

Batch 12 was the only Mabille batch made with plain OCR on column crops that
cut off the right margin. Its glosses lost the ends of lines ("afterwarc",
"in tl middle"), kept the tail of the POS label ("t., to smear"), ran several
entries together ("Henqa ... Hend6, 1) poss. pron, of the 2nd per...") and
split sub-forms out as headwords of their own (Tisa, Heletsa, Vv, La).

historical/mabille/mabille_batch_12_reread.tsv holds the 177 entries printed
on those pages, read on the images of sources/pdfs/Mabille_Adolphe_Sesuto_English_Dictionary.pdf:

    entry_id    PDF page    headword    POS as printed    gloss

The POS column is the printed label ("v. t.", "n.", "poss. pron."), or
"=tag" where the book prints none (the "ho re ..." idioms are verbs).
Glosses are written as in the other Mabille batches: the label dropped,
sub-forms kept inline ("hasana, to become dispersed"), "(d.)" (Dutch) first,
"(from tharō)" last. One word the scan has lost is marked [...].

129 rows keep the ID of the entry they correct; 48 entries the OCR lost are
added; the 17 batch-12 entries left over (sub-forms and fragments, all
contained in a corrected gloss) go to data/lexicon.removed.json.

Usage:
  python pipeline/historical/fix_mabille_batch_12.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fix_jacottet_headwords import _set_headword  # noqa: E402
from fix_paroz_pos import _item  # noqa: E402
from mark_ho_verbs import mark  # noqa: E402

DATA = "historical/mabille/mabille_batch_12_reread.tsv"
PREFIX = "st_MAB_B12_"
SOURCE = "Mabille, re-read from the page image, PDF p.{}"
REASON = "mabille_b12_fragment"

_POS = {
    "n.": ("noun", []),
    "v. t.": ("verb", ["transitive"]),
    "v. n.": ("verb", ["intransitive"]),
    "adv.": ("adverb", []),
    "adj.": ("adjective", []),
    "conj.": ("conjunction", []),
    "prep.": ("preposition", []),
    "interj.": ("interjection", []),
    "pron.": ("pronoun", []),
    "poss. pron.": ("pronoun", ["possessive"]),
    "interr. pron.": ("pronoun", []),
    "ind. pron.": ("pronoun", []),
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


def _new_entry(row):
    eid, hw = row["entry_id"], row["headword"]
    return {
        "entry_id": eid,
        "headword_english": "",
        "pos": [],
        "headword_sesotho": [{"orthographic": hw, "tone_marked": "", "ipa": "", "tone_pattern": ""}],
        "syllables": [hw],
        "morphology": {"root": hw, "noun_class": "unknown", "derivation": "Historical Entry (Mabille Batch 12)"},
        "senses": [{"sense_id": f"{eid}_s1", "definition_en": "", "sesotho_term": [hw]}],
        "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []},
    }


def apply(lexicon, removed, rows):
    """Return (lexicon, newly_removed, changed ids). Safe to re-run."""
    by_id = {e["entry_id"]: e for e in lexicon}
    gone = {e["entry_id"] for e in removed}
    keep = {r["entry_id"] for r in rows}
    changed, added = [], []
    for r in rows:
        e = by_id.get(r["entry_id"])
        if e is None:
            if r["entry_id"] in gone:
                continue
            e = _new_entry(r)
            added.append(e)
        before = json.dumps(e, sort_keys=True, ensure_ascii=False)
        if e["headword_sesotho"][0]["orthographic"] != r["headword"]:
            _set_headword(e, r["headword"])
        e["syllables"] = [r["headword"]]
        e["morphology"]["root"] = r["headword"]
        e["morphology"]["noun_class"] = "unknown"
        e["pos"] = pos_items(r["pos"])
        mark(e)  # "Ho ja, n., food": "ho ..." is a verb
        s = e["senses"][0]
        s["definition_en"] = r["gloss"]
        terms = s.get("sesotho_term") or []
        s["sesotho_term"] = terms if terms and terms[0] == r["headword"] else [r["headword"]]
        s["gloss_source"] = SOURCE.format(r["page"])
        if json.dumps(e, sort_keys=True, ensure_ascii=False) != before:
            changed.append(r["entry_id"])
    newly_removed = [dict(e, removed_reason=REASON) for e in lexicon
                     if e["entry_id"].startswith(PREFIX) and e["entry_id"] not in keep]
    out = [e for e in lexicon if not (e["entry_id"].startswith(PREFIX) and e["entry_id"] not in keep)]
    return out + added, newly_removed, changed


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
    print(f"Lexicon {n} -> {len(lexicon)}; wrote {len(changed)} batch-12 entries; "
          f"recorded {len(newly_removed)} as removed.")
    for e in newly_removed:
        print(f"    {e['headword_sesotho'][0]['orthographic']!r:22} {e['senses'][0]['definition_en'][:60]}")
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
