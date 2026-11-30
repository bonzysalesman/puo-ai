"""Set the POS of Paroz (1946) entries from the abbreviations in their raw lines.

Every Paroz entry reached the lexicon tagged "noun", whatever the book says:
"ahléla (ahlétse) v.t., to judge" was a noun. The raw lines in
historical/paroz/paroz_vocab_raw.json line up one-to-one with the staged
entries in staged_paroz_final.json, so each entry's line is known; its POS
abbreviations (v.t., v.i., adv., conj., ...) give the tags.

Abbreviations are read outside [...] etymologies, in order, with the OCR
spellings the scan produces (v,t. / v.1. / v..i, / vi, / w.tt. / V.i. / n, cl. /
n. ‘cl. / n. ¢l. / n. 3.5). In Paroz
"v.i." and "v.n." are intransitive, "v.tt." doubly transitive (kept as
transitive with source_tag "v.tt."), "v.aux." an auxiliary verb and
"verb.part." the copula ké (a particle). A line with no abbreviation but
the verb shape "ota (otile) to become lean" is a verb. Lines with neither
(cross-references, fragments) keep their tags.

Entries that also hold senses from other dictionaries keep those sources'
tags; the Paroz tags are added and the default "noun" dropped unless the
line itself says n.

Usage:
  python pipeline/historical/fix_paroz_pos.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "export"))
from pos import _label  # noqa: E402

RAW = "historical/paroz/paroz_vocab_raw.json"
STAGED = "historical/staged/staged_paroz_final.json"

_SEP = r"\s?[.,]\s?"
# (pattern, tag, features, source_tag); first match at a position wins.
_ABBREV = [
    (rf"\b[vw]{_SEP}tt[.,]", "verb", ["transitive"], "v.tt."),
    (rf"\b[vw]{_SEP}aux\b", "verb", [], "v.aux."),
    (rf"\bverb\.\s?part\.", "particle", [], "verb.part."),
    (rf"\b[vw]{_SEP}t[.,]", "verb", ["transitive"], "v.t."),
    (r"\b[vw]\s?[.,]*\s?[i1ln]\s?[.,]", "verb", ["intransitive"], "v.i."),  # v.i. v..i, vi,
    (r"\bv\.,", "verb", [], "v."),
    (rf"\bn{_SEP}(?:plur\.\s?)?[‘'¢]?\s?(?:[c¢][il1]\b|\d\.\d)", "noun", [], None),  # n. ‘cl. n. ¢l. n. 3.5
    (r"\bn\.\s?plur\.", "noun", [], None),
    (r"\badj\.", "adjective", [], None),
    (r"\badv\.", "adverb", [], None),
    (r"\bprep\.", "preposition", [], None),
    (r"\bpron\.", "pronoun", [], None),
    (r"\bconj\.", "conjunction", [], None),
    (r"\binterj\.", "interjection", [], None),
]
_VERB_SHAPE = re.compile(r"^\W*\S+\s+\([^)]*\)\s+to\s")
# An abbreviation after one of these words is part of a gloss, not a label:
# "followed by a poss. pron.", "the prep. ké", "after a neg.v.".
_IN_GLOSS = re.compile(r"\b(?:the|a|an|by|of|poss\.|neg\.)\s*$", re.I)


def _item(tag, feats, source):
    item = {"tag": tag, "full": _label(tag, feats)}
    if feats:
        item["features"] = list(feats)
    if source:
        item["source_tag"] = source
    return item


def pos_from_line(line):
    """POS items for a raw Paroz line, in order of appearance; [] if none."""
    text = re.sub(r"\[[^\]]*\]?", " ", line)  # drop etymologies, closed or not
    found = []
    for pat, tag, feats, source in _ABBREV:
        for m in re.finditer(pat, text, flags=re.I):
            if _IN_GLOSS.search(text[:m.start()]):
                continue
            if not any(m.start() < end and start < m.end() for start, end, _ in found):
                found.append((m.start(), m.end(), (tag, tuple(feats), source)))
    out = []
    for _, _, (tag, feats, source) in sorted(found):
        if not any(p["tag"] == tag and p.get("features", []) == list(feats) for p in out):
            out.append(_item(tag, feats, source))
    if not out and _VERB_SHAPE.match(line):
        out.append(_item("verb", [], None))
    return out


def _own(entry, sense):
    return str(sense.get("sense_id", "")).startswith(entry["entry_id"])


def apply(lexicon, raw, staged):
    """Re-tag Paroz entries in place. Return [(entry_id, old tags, new tags, line)]."""
    line_of = {s["entry_id"]: r["_raw"] for s, r in zip(staged, raw) if s.get("entry_id")}
    changes = []
    for e in lexicon:
        line = line_of.get(e["entry_id"])
        if line is None:
            continue
        new = pos_from_line(line)
        if not new:
            continue
        if any(not _own(e, s) for s in e.get("senses", [])):
            # Keep what other sources contribute; the "noun" default goes unless
            # the Paroz line says noun.
            says_noun = any(p["tag"] == "noun" for p in new)
            kept = [p for p in e["pos"] if p["tag"] not in ("unknown",) and (p["tag"] != "noun" or says_noun)]
            for p in new:
                if not any(q["tag"] == p["tag"] and q.get("features") == p.get("features") for q in kept):
                    kept.append(p)
            new = kept
        key = lambda items: [(q["tag"], q.get("features") or []) for q in items]  # noqa: E731
        if key(new) == key(e["pos"]) and not any(q.get("source_tag") == "v.tt." and q not in e["pos"] for q in new):
            continue  # same tags; don't churn source_tag spellings
        if new != e["pos"]:
            changes.append((e["entry_id"], [p["full"] for p in e["pos"]], [p["full"] for p in new], line))
            e["pos"] = new
    return changes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon = load(args.lexicon)
    changes = apply(lexicon, load(RAW), load(STAGED))
    counts = {}
    for _, old, new, _ in changes:
        k = f"{' + '.join(old)} -> {' + '.join(new)}"
        counts[k] = counts.get(k, 0) + 1
    print(f"Re-tagged {len(changes)} Paroz entries:")
    for k, n in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"  {n:4} {k}")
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
