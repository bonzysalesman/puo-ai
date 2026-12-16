"""Give Mabille entries the part of speech the book prints, and clear up odd entries.

Injection kept no POS label for most Mabille entries and tagged them "noun"
("Batōla, To sharpen a grinding stone" was a noun). The staged files still
hold the label the page prints, so each Mabille entry that carries no
source_tag takes its staged label here:

    n. -> noun          v. t. -> verb (transitive)    v. n. -> verb (intransitive)
    v. -> verb          adj., adv., conj., interj., pron., interr. pron.

The label is kept as source_tag, spaced as the book prints it ("v. t.", not
"v.t."). Lines with no label that read "ho re X, ..." are idiom verbs, as in
batch 12. Entries that hold senses from other dictionaries keep their tags.
Batches 3 to 12 are left out: they are re-read on the page images, labels
included (fix_mabille_batch_3.py, fix_mabille_batch_4.py,
fix_mabille_batch_5.py, fix_mabille_batch_6.py,
fix_mabille_batch_7.py, fix_mabille_batches_8_9.py,
fix_mabille_batch_10.py, fix_mabille_batch_11.py, fix_mabille_batch_12.py).

Also:
  - BATLA repeats Mabille's Batla (already a sense of batla) and is removed;
    BATLISA becomes Batlisa, v. t.
  - "Bo (1)", "Bo (2)": the book prints Bo twice; the numbers are dropped.
  - Batch 10 split wrapped lines and sub-forms off as headwords of their own
    ("pèrè e fora litsèbè", "a calf away from its mother", fokolloa). Read on
    the images of pp. 82-84, they go back into the gloss they continue, and
    the fragments are recorded as removed. finahana and finahanya continue
    Fina on p. 81; add_mabille_pp77_81.py folds them into it.

Usage:
  python pipeline/historical/fix_mabille_labels.py [--dry-run]
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fix_jacottet_headwords import _set_headword  # noqa: E402
from fix_paroz_pos import _item  # noqa: E402

STAGED = ["historical/staged/staged_demo*.json", "historical/staged/staged_mabille_a*.json",
          "historical/staged/staged_mabille_batch_1[013].json"]
SKIP = ("st_MAB_B3_", "st_MAB_B4_", "st_MAB_B5_", "st_MAB_B6_", "st_MAB_B7_", "st_MAB_B8_", "st_MAB_B9_", "st_MAB_B10_", "st_MAB_B11_", "st_MAB_B12_")
REASON = "mabille_fragment"

_POS = {
    "n.": ("noun", []),
    "v.": ("verb", []),
    "v. t.": ("verb", ["transitive"]),
    "v. n.": ("verb", ["intransitive"]),
    "adj.": ("adjective", []),
    "adv.": ("adverb", []),
    "conj.": ("conjunction", []),
    "interj.": ("interjection", []),
    "pron.": ("pronoun", []),
    "interr. pron.": ("pronoun", []),
}

# entry_id: (headword or None, gloss) for entries a fragment is merged back into
B10 = "st_MAB_B10_"
MERGE = {
    B10 + "9abc77d4": ("Finyèla", "to draw one's feet or hands together; finyèlla, v. n., to arrive at, "
                       "to reach; to become ripe; finyeletsa, v. t., to cause to arrive; finyetsa (of maize), "
                       "to become ripe."),
    B10 + "2f6a4d96": (None, "to plait (hair, fibres, etc.), to throw backwards; pèrè e fora litsèbè, "
                       "the horse throws its ears backwards; forisa, v. t., to entangle."),
}
# entry_id: (host entry_id, text the fragment continues), built from the stored glosses
FRAGMENTS = [B10 + "49026988", B10 + "3fcf86eb", B10 + "9633809b",  # finyèlla, finyeletsa, finyetsa
             B10 + "b3c6a404",                                     # pèrè e fora litsèbè
             B10 + "2b7981f8", B10 + "6a33ec50",                   # fokolloa, fōkōtsa (Fokola)
             B10 + "c8192a17",                                     # a calf away ... (Fōsa)
             "st_MAB_BATLA"]
FOKOLA, FOSA = B10 + "9d4559f9", B10 + "0bc22fd4"


def norm_label(label):
    return re.sub(r"\.(?=\S)", ". ", label.strip())


def staged_labels():
    out = {}
    for pattern in STAGED:
        for path in sorted(glob.glob(pattern)):
            for s in json.load(open(path, encoding="utf-8")):
                pos = s.get("pos") or []
                if s.get("entry_id") and isinstance(pos, list):
                    out[s["entry_id"]] = [p["tag"] if isinstance(p, dict) else p for p in pos]
    return out


def _own(e):
    return all(str(s["sense_id"]).startswith(e["entry_id"]) for s in e["senses"])


def pos_for(entry, labels):
    """The POS items an unlabelled Mabille entry should carry, or None to leave it."""
    eid = entry["entry_id"]
    if not eid.startswith("st_MAB_") or eid.startswith(SKIP) or not _own(entry):
        return None
    if any(p.get("source_tag") for p in entry["pos"]):
        return None
    lab = labels.get(eid)
    if lab and len(lab) == 1 and norm_label(lab[0]) in _POS:
        label = norm_label(lab[0])
        tag, feats = _POS[label]
        return [_item(tag, feats, label)]
    if lab is not None and lab in ([], [""]) and entry["senses"][0]["definition_en"].startswith("ho re "):
        return [_item("verb", [], None)]
    return None


def _merge_glosses(by_id):
    fok = by_id[FOKOLA]["senses"][0]["definition_en"]
    rest = by_id[B10 + "2b7981f8"]["senses"][0]["definition_en"]
    fokotsa = by_id[B10 + "6a33ec50"]["senses"][0]["definition_en"]
    if fok.endswith("they have (no strength)") and rest.startswith("(no strength or courage for the work); "):
        fok = (fok[:-len("(no strength)")] + "no strength or courage for the work; "
               + rest[len("(no strength or courage for the work); "):].rstrip(".") + "; fōkōtsa, v. t., " + fokotsa)
    fosa = by_id[FOSA]["senses"][0]["definition_en"]
    if fosa.endswith("to drive (a calf)"):
        fosa = fosa[:-len("(a calf)")] + "a calf away from its mother, that it may not suck anymore."
    return {FOKOLA: (None, fok), FOSA: (None, fosa)}


def apply(lexicon, removed, labels):
    """Return (lexicon, newly_removed, [(entry_id, what)]). Safe to re-run."""
    by_id = {e["entry_id"]: e for e in lexicon}
    changes = []
    merge = dict(MERGE)
    if all(f in by_id for f in (B10 + "2b7981f8", B10 + "6a33ec50")):
        merge.update(_merge_glosses(by_id))
    for eid, (hw, gloss) in merge.items():
        e = by_id.get(eid)
        if e is None:
            continue
        if hw and e["headword_sesotho"][0]["orthographic"] != hw:
            _set_headword(e, hw)
            e["morphology"]["root"] = hw
            changes.append((eid, "headword " + hw))
        if e["senses"][0]["definition_en"] != gloss:
            e["senses"][0]["definition_en"] = gloss
            changes.append((eid, "gloss"))
    for eid, hw in (("st_MAB_DEMO_e0bdcc83", "Bo"), ("st_MAB_DEMO_f0edd157", "Bo"), ("st_MAB_BATLISA", "Batlisa")):
        e = by_id.get(eid)
        if e and e["headword_sesotho"][0]["orthographic"] != hw:
            _set_headword(e, hw)
            e["syllables"] = [hw]
            e["morphology"]["root"] = hw
            changes.append((eid, "headword " + hw))
    fixed = {"st_MAB_DEMO_e0bdcc83": [_item("prefix", [], None)], "st_MAB_DEMO_f0edd157": [_item("prefix", [], None)],
             "st_MAB_BATLISA": [_item("verb", ["transitive"], "v. t.")]}
    for e in lexicon:
        # The OCR batch kept some headwords in full capitals.
        hs = e.get("headword_sesotho") or []
        if e["entry_id"].startswith("st_MAB_") and len(hs) == 1:
            hw = hs[0].get("orthographic", "")
            if len(hw) > 1 and hw.isupper():
                new_hw = hw.capitalize()
                _set_headword(e, new_hw)
                e["syllables"] = [new_hw]
                e["morphology"]["root"] = new_hw
                changes.append((e["entry_id"], "headword " + new_hw))
        new = fixed.get(e["entry_id"]) or pos_for(e, labels)
        if new is None:
            continue
        if new != e["pos"]:
            e["pos"] = new
            changes.append((e["entry_id"], "pos " + new[0]["full"]))
        if new[0]["tag"] != "noun" and e["morphology"].get("noun_class") != "unknown":
            e["morphology"]["noun_class"] = "unknown"
            changes.append((e["entry_id"], "noun_class unknown"))
    gone = set(FRAGMENTS)
    newly_removed = [dict(e, removed_reason=REASON) for e in lexicon if e["entry_id"] in gone]
    return [e for e in lexicon if e["entry_id"] not in gone], newly_removed, changes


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
    lexicon, newly_removed, changes = apply(lexicon, removed, staged_labels())
    kinds = {}
    for _, what in changes:
        k = what.split(" ")[0] if not what.startswith("pos") else what
        kinds[k] = kinds.get(k, 0) + 1
    print(f"Lexicon {n} -> {len(lexicon)}; {len(changes)} changes; recorded {len(newly_removed)} as removed.")
    for k, v in sorted(kinds.items(), key=lambda kv: -kv[1]):
        print(f"  {v:4} {k}")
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
