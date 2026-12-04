"""Re-read the Casalis G-O pages on the page images, held entries included.

The G-O batches were staged from the Internet Archive OCR of
sources/pdfs/englishsothovoca00casauoft.pdf. The entries that reached the
lexicon are garbled too ("kamore o khololiali" for "kamore e khōlōhali",
"(to stop ) ho enia," for "(to stop) ho èma, ho re futla; ..."), and a wrapped
line often swallowed the next entry (Hack inside Habituate, Hair inside
Hailstone). casalis_go_held.py lists the 192 entries that never got in.

historical/casalis/casalis_go_read.tsv holds every entry printed on the pages
read so far, one row each:

    entry_id  PDF page  English headword  POS as printed  Sesotho headword  gloss

The gloss is the whole Sesotho side as printed, its English sub-headwords in
plain text; words broken at a line end are joined, misprints are kept
("hlōlōheloa,"), and so are the 1915 letters (š, ō, è). The Sesotho headword
is the first equivalent, without an English gloss in brackets.

Row IDs:
  - an entry of the lexicon -> that entry is corrected (it must have one sense);
  - a held G-O entry (casalis_go_held.json) -> it is added under its staged ID;
  - st_CAS_P<page>_<hash> -> an entry the OCR lost, added.

Usage:
  python pipeline/historical/fix_casalis_go_pages.py [--dry-run]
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

DATA = "historical/casalis/casalis_go_read.tsv"
HELD = "historical/casalis/casalis_go_held.json"
SOURCE = "Casalis, read from the page image, PDF p.{}"
DERIVATION = "Historical Entry (Casalis, re-read)"

_POS = {
    "n.": ("noun", []),
    "v.": ("verb", []),
    "adj.": ("adjective", []),
    "adv.": ("adverb", []),
    "prep.": ("preposition", []),
    "conj.": ("conjunction", []),
    "interj.": ("interjection", []),
    "pron.": ("pronoun", []),
}


def pos_items(label):
    tag, feats = _POS[label]
    return [_item(tag, feats, label)]


def load_rows(path=DATA):
    rows = []
    for line in open(path, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        eid, page, en, pos, st, gloss = line.rstrip("\n").split("\t")
        rows.append(dict(entry_id=eid, page=int(page), english=en, pos=pos, sesotho=st, gloss=gloss))
    return rows


def held_ids(path=HELD):
    with open(path, encoding="utf-8") as f:
        return {x["entry_id"] for x in json.load(f)}


def _fill(e, r):
    e["headword_english"] = r["english"]
    e["pos"] = pos_items(r["pos"])
    e["headword_sesotho"] = [{"orthographic": r["sesotho"], "tone_marked": "", "ipa": "", "tone_pattern": ""}]
    e["syllables"] = [r["sesotho"]]
    if e["pos"][0]["tag"] != "noun":
        e["morphology"]["noun_class"] = "unknown"
    s = e["senses"][0]
    s["definition_en"] = r["gloss"]
    s["sesotho_term"] = [r["sesotho"]]
    s["gloss_source"] = SOURCE.format(r["page"])


def _new(r):
    e = {"entry_id": r["entry_id"], "headword_english": "", "pos": [], "headword_sesotho": [], "syllables": [],
         "morphology": {"root": "", "derivation": DERIVATION, "noun_class": "unknown"},
         "senses": [{"sense_id": r["entry_id"] + ".sense_1", "definition_en": "", "sesotho_term": []}],
         "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []}}
    _fill(e, r)
    return e


def apply(lexicon, rows, held):
    """Return (lexicon, changed ids). Safe to re-run."""
    by_id = {e["entry_id"]: e for e in lexicon}
    changed, after = [], {}
    prev = None
    for r in rows:
        eid = r["entry_id"]
        e = by_id.get(eid)
        if e is None:
            if not (eid in held or eid.startswith("st_CAS_P")):
                raise ValueError(f"{eid}: not in the lexicon, not held, not a new ID")
            e = _new(r)
            after.setdefault(prev, []).append(e)
            by_id[eid] = e
            changed.append(eid)
        else:
            if len(e["senses"]) != 1:
                raise ValueError(f"{eid}: has {len(e['senses'])} senses")
            before = json.dumps(e, sort_keys=True)
            _fill(e, r)
            if json.dumps(e, sort_keys=True) != before:
                changed.append(eid)
        prev = eid
    if not after:
        return lexicon, changed
    out = []

    def place(e):
        out.append(e)
        for new in after.get(e["entry_id"], []):  # new entries in a row follow each other
            place(new)

    for e in lexicon:
        place(e)
    placed = {e["entry_id"] for e in out}
    out += [e for es in after.values() for e in es if e["entry_id"] not in placed]
    return out, changed


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    with open(args.lexicon, encoding="utf-8") as f:
        lexicon = json.load(f)
    n = len(lexicon)
    lexicon, changed = apply(lexicon, load_rows(), held_ids())
    print(f"Lexicon {n} -> {len(lexicon)}; wrote {len(changed)} entries.")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(args.lexicon, bdir)
    with open(args.lexicon, "w", encoding="utf-8") as f:
        json.dump(lexicon, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon}.")


if __name__ == "__main__":
    main()
