"""Add Mabille PDF pp. 89-91 (Haiaha to Hara), which no batch had read.

Batch 11 stops in the left column of p. 89 (Hahōlōha) and batch 12 starts on
p. 92 (Haramorao). historical/mabille/mabille_pp89_91_read.tsv holds what is
printed in between, read on the images of
sources/pdfs/Mabille_Adolphe_Sesuto_English_Dictionary.pdf, in the format of
the batch 8/9 re-read (fix_mabille_batches_8_9.py):

    entry_id    PDF page    headword    POS as printed    gloss

the printed label, or "=tag" where the book prints none; glosses with the
label dropped, sub-forms inline, "(d.)" first and "(from X)" or "(dim. of X)"
last. Headword variants printed beside the headword ("Hamara, hamarèla")
end the gloss as "also X". Misprints are kept as printed.

The ID column says what each row is:
  - st_MAB_P89_*: an entry no batch had (70 rows), added here;
  - st_MAB_B11_*: a batch 11 entry on the left column of p. 89 (10 rows),
    re-read on the image: Hahōlōha ends "to fall, to draw, aside." on the
    page, not "to fall, to tumble down (like a wall)", and the adverbs take
    their printed label;
  - st_MAB_B11_11f7950d_s1: Haha, which starts at the foot of p. 88 and
    runs onto p. 89. Its batch 11 entry was merged as a sense of Paroz haha;
    only that sense is corrected, and its staged entry is listed in the
    host's merged_from so injection does not bring the old copy back.

Usage:
  python pipeline/historical/add_mabille_pp89_91.py [--dry-run]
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

DATA = "historical/mabille/mabille_pp89_91_read.tsv"
PREFIX = "st_MAB_P89_"
SOURCE = "Mabille, read from the page image, PDF p.{}"
DERIVATION = "Historical Entry (Mabille pp. 89-91)"

_POS = {
    "n.": ("noun", []),
    "v. t.": ("verb", ["transitive"]),
    "v. n.": ("verb", ["intransitive"]),
    "adv.": ("adverb", []),
    "conj.": ("conjunction", []),
    "interj.": ("interjection", []),
    "interr. part.": ("particle", []),
    "dem. pron.": ("pronoun", []),
    "poss. pron.": ("pronoun", ["possessive"]),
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


def _new_entry(row, derivation=DERIVATION):
    eid, hw = row["entry_id"], row["headword"]
    return {
        "entry_id": eid,
        "headword_english": "",
        "pos": [],
        "headword_sesotho": [{"orthographic": hw, "tone_marked": "", "ipa": "", "tone_pattern": ""}],
        "syllables": [hw],
        "morphology": {"root": hw, "noun_class": "unknown", "derivation": derivation},
        "senses": [{"sense_id": f"{eid}_s1", "definition_en": "", "sesotho_term": [hw]}],
        "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []},
    }


def _set_sense(s, row, source=SOURCE):
    s["definition_en"] = row["gloss"]
    terms = s.get("sesotho_term") or []
    s["sesotho_term"] = terms if terms and terms[0] == row["headword"] else [row["headword"]]
    s["gloss_source"] = source.format(row["page"])


def _dump(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


def apply(lexicon, removed, rows, prefix=PREFIX, derivation=DERIVATION, source=SOURCE, pos=None):
    """Return (lexicon, changed ids). Safe to re-run.

    Rows whose ID starts with `prefix` and is not in the lexicon are added;
    other IDs must name an entry, or a sense ("..._s1") merged elsewhere."""
    pos = pos or pos_items
    by_id = {e["entry_id"]: e for e in lexicon}
    host_of = {s["sense_id"]: (e, s) for e in lexicon for s in e["senses"]}
    gone = {e["entry_id"] for e in removed}
    changed, added = [], []
    for r in rows:
        eid = r["entry_id"]
        if eid.endswith("_s1") and eid in host_of:          # a sense merged into another entry
            host, s = host_of[eid]
            before = _dump([s, host.get("merged_from")])
            _set_sense(s, r, source)
            sid = eid[:-len("_s1")]
            if sid not in (host.get("merged_from") or []):
                host["merged_from"] = list(host.get("merged_from") or []) + [sid]
            if _dump([s, host.get("merged_from")]) != before:
                changed.append(eid)
            continue
        e = by_id.get(eid)
        if e is None:
            if eid in gone or not eid.startswith(prefix):
                continue
            e = _new_entry(r, derivation)
            added.append(e)
        before = _dump(e)
        if e["headword_sesotho"][0]["orthographic"] != r["headword"]:
            _set_headword(e, r["headword"])
        e["syllables"] = [r["headword"]]
        e["morphology"]["root"] = r["headword"]
        e["morphology"]["noun_class"] = "unknown"
        e["pos"] = pos(r["pos"])
        _set_sense(next(s for s in e["senses"] if s["sense_id"].endswith(eid + "_s1")), r, source)
        if _dump(e) != before:
            changed.append(eid)
    return lexicon + added, changed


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
    lexicon, changed = apply(lexicon, removed, load_rows())
    print(f"Lexicon {n} -> {len(lexicon)}; wrote {len(changed)} entries and senses.")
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
