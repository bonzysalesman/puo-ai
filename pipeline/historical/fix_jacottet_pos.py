"""Set the POS of Jacottet (1906) noun-list entries from the book's own labels.

The noun vocabulary (book pp. 198-210) prints two kinds of line:

    bohlale (6), wisdom, cunning; adj., wise, cunning     a noun: it has a class
    habonolo, adv., softly                                  no class: the label says what it is

The first parse tagged nearly all of them "noun" and guessed a noun class, so
"habonolo, adv., softly" was a class-9 noun. Here an entry is a noun if its
raw line (historical/jacottet/jacottet_nouns_raw.json) has a class, and each
POS abbreviation in its gloss (adv., conj., prep., adj., int., verb. part.,
loc.) adds a tag, in order: "bohlale" is noun + adjective. OCR spellings of
the labels are accepted (ady., couj., con}., ad]., udj., ndj.). A label after
"with", "the", "by" ... is part of the gloss ("with int. pron."). Entries
that end up with no noun tag lose the guessed noun class.

Classes 1-8 already on an entry are the book's (9, 15 and "1/3" were guessed),
so such an entry whose gloss opens with a meaning stays a noun even where the
scan lost its "(6)".

Entries rebuilt by fix_jacottet_column_audit.py or re-read by
fix_jacottet_misread_headwords.py take their class from there.
The verb list (entries "ho ...") is not touched.

Usage:
  python pipeline/historical/fix_jacottet_pos.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fix_jacottet_column_audit import FIX as AUDIT_FIX, NEW as AUDIT_NEW, new_id  # noqa: E402
from fix_jacottet_misread_headwords import FIX as HEADWORD_FIX  # noqa: E402
from fix_paroz_pos import _IN_GLOSS, _item  # noqa: E402

RAW = "historical/jacottet/jacottet_nouns_raw.json"
STAGED = "historical/staged/staged_jacottet_final.json"

# (pattern, tag, features, source_tag); earlier patterns win where they overlap.
_ABBREV = [
    (r"\bverb\.?\s?part\b", "particle", [], "verb. part."),
    (r"\bverb\.?\s?conj\b", "conjunction", [], "verb. conj."),
    (r"\bad[vy]\b\.?", "adverb", [], None),
    (r"(?:\b[aun]dj\b\.?|\bad\])", "adjective", [], None),
    (r"(?:\bco[nu]j\b|\bvonj\b|\bcou\]|\bcon\})", "conjunction", [], None),
    (r"\b(?:prep|piep)\b", "preposition", [], None),
    (r"\b(?:int|interj)\b\.", "interjection", [], None),
    (r"\bpron\b\.", "pronoun", [], None),
    (r"\bloc\b(?!\.?\s*of)\.?", "noun", ["locative", "proper"], "loc."),
]

# Cross-references the book prints without a label take the tag of the entry
# they point to: "santhao, see kasanthao" (kasanthao, adv., backwards);
# "kateng, see kamoo" (kamoo .... kateng, conj., as... as).
UNLABELLED = {
    "st_JAC_17ddc47d": ["adverb"],
    "st_JAC_0f65f531": ["conjunction"],
}


def pos_from_gloss(gloss):
    """POS items for the labels in a Jacottet gloss, in order of appearance."""
    found = []
    for pat, tag, feats, source in _ABBREV:
        for m in re.finditer(pat, gloss, flags=re.I):
            if _IN_GLOSS.search(gloss[:m.start()]) or re.search(r"\bwith\s+(?:\w+\.\s*)?$", gloss[:m.start()], re.I):
                continue
            if not any(m.start() < end and start < m.end() for start, end, _ in found):
                found.append((m.start(), m.end(), (tag, tuple(feats), source)))
    out = []
    for _, _, (tag, feats, source) in sorted(found):
        if not any(p["tag"] == tag for p in out):
            out.append(_item(tag, feats, source))
    return out


def _starts_with_meaning(gloss):
    """True if the gloss opens with a meaning ("laziness; adj., lazy"), not a label or variant."""
    first = re.match(r"\W*([^,;]+)", gloss)
    return bool(first) and not pos_from_gloss(first.group(1)) and ";" in gloss


def noun_classes(raw, staged):
    """entry_id -> class printed in the book, or None, for every noun-list entry."""
    cls = {s["entry_id"]: (str(r["class"]) if r.get("class") else None) for s, r in zip(staged, raw)}
    for eid, spec in AUDIT_FIX.items():
        if spec[3] is not None:  # None there means "class unchanged"
            cls[eid] = None if spec[3] == "unknown" else spec[3]
    for headword, _, _, noun_class, page in AUDIT_NEW:
        cls[new_id(headword, page)] = noun_class
    for eid, spec in HEADWORD_FIX.items():
        if spec[3] is not None:
            cls[eid] = spec[3]
    return cls


def apply(lexicon, raw, staged):
    """Re-tag noun-list entries in place. Return [(entry_id, old, new)]."""
    cls = noun_classes(raw, staged)
    changes = []
    for e in lexicon:
        eid = e["entry_id"]
        if eid not in cls:
            continue
        own = [s for s in e["senses"] if s["sense_id"].startswith(eid)]
        if not own:
            continue
        gloss = own[0]["definition_en"]
        labels = pos_from_gloss(gloss) or [_item(t, [], None) for t in UNLABELLED.get(eid, [])]
        klass = cls[eid]
        old_nc = e["morphology"].get("noun_class")
        if not klass and re.fullmatch(r"[1-8]", str(old_nc)) and labels and _starts_with_meaning(gloss):
            klass = old_nc  # the scan lost "(6)" in "botsoa (6), laziness; adj., lazy"
        new = ([_item("noun", [], None)] if klass else []) + labels
        merged = []
        for p in new:
            if not any(q["tag"] == p["tag"] for q in merged):
                merged.append(p)
        if not merged:
            continue  # no class and no label: leave it
        # Senses merged in from other dictionaries keep their tags (and the class, if noun).
        if len(own) != len(e["senses"]):
            merged += [p for p in e["pos"] if p["tag"] != "unknown"
                       and not any(q["tag"] == p["tag"] for q in merged)]
        new_nc = old_nc
        if not any(p["tag"] == "noun" for p in merged):
            new_nc = "unknown"
        elif klass and old_nc != klass:
            new_nc = klass
        key = lambda items: [(q["tag"], q.get("features") or []) for q in items]  # noqa: E731
        if key(merged) != key(e["pos"]) or new_nc != old_nc:
            changes.append((eid, ([p["full"] for p in e["pos"]], old_nc), ([p["full"] for p in merged], new_nc)))
            e["pos"] = merged
            e["morphology"]["noun_class"] = new_nc
    return changes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--show", type=int, default=0, help="print this many changed entries")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon = load(args.lexicon)
    changes = apply(lexicon, load(RAW), load(STAGED))
    counts = {}
    for _, (old, oc), (new, nc) in changes:
        k = f"{' + '.join(old)} -> {' + '.join(new)}" + (f"  (class {oc} -> {nc})" if oc != nc else "")
        counts[k] = counts.get(k, 0) + 1
    print(f"Re-tagged {len(changes)} Jacottet entries:")
    for k, n in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"  {n:4} {k}")
    by_id = {e["entry_id"]: e for e in lexicon}
    for eid, old, new in changes[:args.show]:
        e = by_id[eid]
        print(f"    {e['headword_sesotho'][0]['orthographic']:16} {old} -> {new} | {e['senses'][0]['definition_en'][:50]}")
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
