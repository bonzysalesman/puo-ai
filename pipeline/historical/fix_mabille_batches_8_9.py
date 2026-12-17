"""Replace Mabille batches 8 and 9 (PDF pp. 68-76, Cheba to Fale) with a reading of the page images.

The vision transcription of these pages invented glosses ("Eka ... to give;
to give oneself"; "Chemane, a kind of small beer" for "Chemane, n., boys"),
misread headwords ("Eks" for Eka, "Eee, (d.) to narrow" for "E(è)ge (d.),
n., harrow", "Ekeba" for Faba) and labels ("Ekeka, v. t." for "Eka-eka,
v. n."), and staging dropped every label, so all were tagged "noun".

historical/mabille/mabille_batches_8_9_reread.tsv holds the 209 entries
printed on those pages (D and the start of F included), read on the images
of sources/pdfs/Mabille_Adolphe_Sesuto_English_Dictionary.pdf:

    entry_id    PDF page    headword    POS as printed    gloss

as in batch 12 (fix_mabille_batch_12.py): the printed label, or "=tag" where
the book prints none; glosses with the label dropped, sub-forms inline,
"(d.)", "(e.)" or "(f.)" (Dutch, English, French) first and "(from X)" last.
Numbered senses ("1) rel. pron. ... 2) pers. pron. ...") stay in one gloss.

164 rows keep the ID of the entry they correct; 35 entries are added. Ten
rows are senses that an earlier merge put into another entry (e, ea,
chelete, fa, ere, etsa, etselletsa); the ID column holds the sense_id, only
that sense's gloss is corrected, and its staged entry is listed in the host's
merged_from so injection does not bring the old copy back. The 8 batch 8/9 entries left over
(not printed: Choa, Eke, Ekeletsa, Esitaneng, Emplos, Fakana, Fakisa, and
"Eaba", a piece of the gloss of Ea) and 3 senses repeating another
(etselletsa, Etsoare ha, Etsoe) are recorded as removed.

Usage:
  python pipeline/historical/fix_mabille_batches_8_9.py [--dry-run]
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

DATA = "historical/mabille/mabille_batches_8_9_reread.tsv"
STAGED = ["historical/staged/staged_mabille_batch_8.json", "historical/staged/staged_mabille_batch_9.json"]
PREFIXES = ("st_MAB_B8_", "st_MAB_B9_")
SOURCE = "Mabille, re-read from the page image, PDF p.{}"
REASON = "mabille_b8_b9_not_printed"
# senses repeating another sense; their staged entries are recorded as removed
DROP_SENSES = ["st_MAB_B9_05fe356b_s1", "st_MAB_B9_2d45b8a8_s1", "st_MAB_B9_8ad62c99_s1"]

_PRON = ("pron.", "rel. pron.", "pers. pron.", "dem. pron.", "subst. pron.", "interr. pron.",
         "interr. indef. pron.", "pron. inter.")
_POS = {
    "n.": ("noun", []),
    "v. t.": ("verb", ["transitive"]),
    "v. n.": ("verb", ["intransitive"]),
    "aux.": ("verb", []),
    "adv.": ("adverb", []),
    "adj.": ("adjective", []),
    "conj.": ("conjunction", []),
    "interj.": ("interjection", []),
    "interr.": ("interjection", []),
    "interr. part.": ("particle", []),
    "poss. pron.": ("pronoun", ["possessive"]),
    **{p: ("pronoun", []) for p in _PRON},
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
    batch = "8" if eid.startswith("st_MAB_B8_") else "9"
    return {
        "entry_id": eid,
        "headword_english": "",
        "pos": [],
        "headword_sesotho": [{"orthographic": hw, "tone_marked": "", "ipa": "", "tone_pattern": ""}],
        "syllables": [hw],
        "morphology": {"root": hw, "noun_class": "unknown",
                       "derivation": f"Historical Entry (Mabille Batch {batch})"},
        "senses": [{"sense_id": f"{eid}_s1", "definition_en": "", "sesotho_term": [hw]}],
        "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []},
    }


def _set_sense(s, row):
    s["definition_en"] = row["gloss"]
    terms = s.get("sesotho_term") or []
    s["sesotho_term"] = terms if terms and terms[0] == row["headword"] else [row["headword"]]
    s["gloss_source"] = SOURCE.format(row["page"])


def apply(lexicon, removed, rows, staged=()):
    """Return (lexicon, newly_removed, changed ids). Safe to re-run."""
    by_id = {e["entry_id"]: e for e in lexicon}
    sense_of = {s["sense_id"]: s for e in lexicon for s in e["senses"]}
    host_of = {s["sense_id"]: e for e in lexicon for s in e["senses"]}
    gone = {e["entry_id"] for e in removed}
    keep = {r["entry_id"] for r in rows}
    changed, added = [], []
    for r in rows:
        before_s = None
        if r["entry_id"].endswith("_s1") and r["entry_id"] in sense_of:   # a sense merged elsewhere
            s, host = sense_of[r["entry_id"]], host_of[r["entry_id"]]
            before_s = json.dumps([s, host.get("merged_from")], sort_keys=True, ensure_ascii=False)
            _set_sense(s, r)
            # the staged entry this sense came from: known as merged, so it is not injected again
            sid = r["entry_id"][:-len("_s1")]
            if sid != host["entry_id"] and sid not in (host.get("merged_from") or []):
                host["merged_from"] = list(host.get("merged_from") or []) + [sid]
            if json.dumps([s, host.get("merged_from")], sort_keys=True, ensure_ascii=False) != before_s:
                changed.append(r["entry_id"])
            continue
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
        _set_sense(next(s for s in e["senses"] if s["sense_id"].endswith(r["entry_id"] + "_s1")), r)
        if json.dumps(e, sort_keys=True, ensure_ascii=False) != before:
            changed.append(r["entry_id"])
    # senses that repeat another: drop, and record their staged entries as removed
    staged_by_id = {s["entry_id"]: s for s in staged if s.get("entry_id")}
    newly_removed = []
    for e in lexicon:
        kept = [s for s in e["senses"] if s["sense_id"] not in DROP_SENSES]
        for s in e["senses"]:
            if s["sense_id"] in DROP_SENSES:
                sid = s["sense_id"][:-len("_s1")]
                if sid not in gone:
                    src = staged_by_id.get(sid, {"entry_id": sid, "senses": [s]})
                    newly_removed.append(dict(src, removed_reason=REASON + "_repeat"))
                changed.append(s["sense_id"])
        e["senses"] = kept
    leftover = lambda e: e["entry_id"].startswith(PREFIXES) and e["entry_id"] not in keep  # noqa: E731
    newly_removed += [dict(e, removed_reason=REASON) for e in lexicon if leftover(e) and e["entry_id"] not in gone]
    return [e for e in lexicon if not leftover(e)] + added, newly_removed, changed


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon, removed = load(args.lexicon), load(args.removed)
    staged = [s for path in STAGED for s in load(path)]
    n = len(lexicon)
    lexicon, newly_removed, changed = apply(lexicon, removed, load_rows(), staged)
    print(f"Lexicon {n} -> {len(lexicon)}; wrote {len(changed)} batch 8/9 entries and senses; "
          f"recorded {len(newly_removed)} as removed.")
    for e in newly_removed:
        hw = (e.get("headword_sesotho") or [{}])[0].get("orthographic", "?")
        print(f"    {e['entry_id']:24} {hw!r:16} {e['senses'][0]['definition_en'][:55]}")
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
