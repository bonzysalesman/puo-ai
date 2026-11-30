"""Fix Jacottet (1906) entries with a wrong headword, gloss or part of speech.

These were left over by the fragment repair: the gloss could not be joined
because the headword itself was wrong (an English gloss word parsed as the
Sesotho headword, or OCR noise), or the old gloss was garbled. Each fix was
read from the scan (Internet Archive practicalmethodt00jacorich, see
historical/jacottet/jacottet_nouns_column_ocr.json) and the page image.

Fragment entries that belong to a fixed entry are removed (kept in
data/lexicon.removed.json); attested ones are kept and reported.

Usage:
  python pipeline/historical/fix_jacottet_headwords.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "export"))
from pos import _label, canonicalize_pos  # noqa: E402

# entry_id: dict(headword, gloss, noun_class, pos, fold_into, evidence)
#   fold_into: the entry is the second line of another entry; its gloss is
#   already in that entry's new gloss, so the entry itself is removed.
FIXES = {
    "st_JAC_63404088": dict(gloss="fourth; la bone, Thursday", noun_class="6",
                            evidence='p.198: "bone (6), sixth; la bone, Thursday"; '
                                     '"sixth" struck out and "fourth" written in by hand'),
    "st_JAC_9c0e2cbe": dict(gloss="night; bosiu bo boholo, midnight", noun_class="6",
                            evidence='p.198: "bosiu (6) masiu, night: bosiu bo boholo, midnight"'),
    "st_JAC_53d15f88": dict(headword="fatše", gloss="adv., on the ground, down", pos="adverb",
                            evidence='p.199: "fatše, adv., on the ground, down"; '
                                     'OCR read "Jat 8e" and wrapped the gloss after fariki'),
    # The four Mabille verbs merged into hoba are split off by
    # pipeline/export/split_homographs.py; this entry is the conjunction only.
    "st_JAC_4273fe63": dict(gloss="conj., that (expressing a fact, see L. 41, §3)", pos="conj.",
                            evidence='p.200: "hoba, conj., that (expressing a fact, see L. 41, §3)"'),
    # The printed etymology uses a period slur for Nguni speakers; the gloss names the languages.
    "st_JAC_16df2207": dict(gloss="lifaqane (from the Nguni languages), the wars of 1821-1825",
                            evidence='p.199: "faqane (5) lifaqane (from the [Nguni]), the wars of 1821-1825"; '
                                     'the gloss wraps across the column break'),
    "st_JAC_5d432eb5": dict(fold_into="st_JAC_16df2207",
                            evidence='"kathr), the wars of 1821-" is the second line of faqane'),
    "st_JAC_72a2fac4": dict(headword="fariki", gloss="for., pig, pork",
                            evidence='p.199: "fariki (5) lifariki, for., pig, pork"'),
    "st_JAC_37bfb550": dict(gloss="adj., great, big, old", pos="adjective",
                            evidence='p.200: "—holo, adj., great, big, old" (adjective root)'),
    "st_JAC_a234106a": dict(headword="katse", gloss="for., cat", noun_class="5",
                            evidence='p.201: "katse (5) likatse, for., cat"'),
    "st_JAC_a8cb37cc": dict(gloss="a fine person; adj., good, virtuous",
                            evidence='p.202: "khabane (5) likhabane, a fine person; adj., good, virtuous"'),
    "st_JAC_ab4fdce3": dict(fold_into="st_JAC_a8cb37cc",
                            evidence='"person; adj., good, vir-tuous" is the second line of khabane'),
    "st_JAC_3921f84a": dict(headword="lihlong", gloss="no sing., shame, bashfulness; adj., shameful, bashful",
                            evidence='p.204: "lihlong (5), no sing., shame, bashfulness; adj., sha-mefull, bashful"'),
    "st_JAC_86cf615a": dict(fold_into="st_JAC_3921f84a",
                            evidence='"bashfulness; adj, sha-" is the second line of lihlong'),
    "st_JAC_2eefd84b": dict(headword="sesu",
                            evidence='p.209: "sesu (4) lisu, dung used as fuel"'),
}
# Wrapped-line fragments of the entries above.
FRAGMENTS = {
    "st_JAC_17b26760": "Thursda|y: end of bone",
    "st_JAC_3f0cc642": "tuou|s: end of khabane",
    "st_JAC_75cf3e9d": "mefnl, bashfal: end of lihlong",
    "st_JAC_36e8b0a9": "used|as: middle of sesu, parsed after sethunya",
}


def pos_list(raw):
    """Canonical POS list for one raw tag or several; same-tag features are combined."""
    out = {}
    for r in [raw] if isinstance(raw, str) else raw:
        for item in canonicalize_pos(r):
            item.pop("source_tag", None)
            if item["tag"] in out:
                feats = out[item["tag"]].setdefault("features", [])
                feats.extend(f for f in item.get("features", []) if f not in feats)
                out[item["tag"]]["full"] = _label(item["tag"], feats)
            else:
                out[item["tag"]] = item
    return list(out.values())


def _set_headword(e, new):
    old = e["headword_sesotho"][0]["orthographic"]
    e["headword_sesotho"][0]["orthographic"] = new
    if e.get("syllables") == [old]:
        e["syllables"] = [new]
    for s in e["senses"]:
        s["sesotho_term"] = [new if t == old else t for t in s.get("sesotho_term", [])]


def apply_fixes(lexicon, attestations, fixes=FIXES, fragments=FRAGMENTS):
    by_id = {e["entry_id"]: e for e in lexicon}
    attested = {a.get("sense_id") for a in attestations}
    is_attested = lambda e: any(s["sense_id"] in attested for s in e["senses"])  # noqa: E731
    fixed, gone, notes = [], {}, []
    for eid, fx in fixes.items():
        e = by_id.get(eid)
        if e is None:
            notes.append(f"{eid}: not found")
            continue
        if fx.get("fold_into"):
            if is_attested(e):
                notes.append(f"{eid}: attested, not folded")
            else:
                gone[eid] = "jacottet_folded_into_" + fx["fold_into"]
            continue
        s = e["senses"][0]
        if fx.get("headword"):
            _set_headword(e, fx["headword"])
        if fx.get("gloss"):
            s["definition_en"] = fx["gloss"]
        if fx.get("noun_class"):
            e.setdefault("morphology", {})["noun_class"] = fx["noun_class"]
        if fx.get("pos"):                       # replaces the parser's guessed "noun"
            e["pos"] = pos_list(fx["pos"])
        s["gloss_source"] = "Jacottet 1906, corrected from the scan: " + fx["evidence"]
        fixed.append(eid)
    for eid, why in fragments.items():
        e = by_id.get(eid)
        if e is None:
            notes.append(f"fragment {eid}: not found")
        elif is_attested(e):
            notes.append(f"fragment {eid} ({why}): attested, kept")
        else:
            gone[eid] = "jacottet_gloss_fragment"
    kept = [e for e in lexicon if e["entry_id"] not in gone]
    removed = [dict(e, removed_reason=gone[e["entry_id"]]) for e in lexicon if e["entry_id"] in gone]
    return kept, removed, fixed, notes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--attestations", default="data/attestations.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon = load(args.lexicon)
    kept, removed, fixed, notes = apply_fixes(lexicon, load(args.attestations))
    print(f"Entries fixed: {len(fixed)}; entries removed: {len(removed)}")
    for n in notes:
        print("  note:", n)
    for e in kept:
        if e["entry_id"] in fixed:
            print(f"  {e['headword_sesotho'][0]['orthographic']:8} {[p['tag'] for p in e['pos']]} "
                  f"cl.{e.get('morphology', {}).get('noun_class')}: {e['senses'][0]['definition_en']}")
    for e in removed:
        print(f"  removed {e['headword_sesotho'][0]['orthographic']!r} ({e['removed_reason']})")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(args.lexicon, bdir)
    prev = load(args.removed) if os.path.exists(args.removed) else []
    for obj, path in ((kept, args.lexicon), (prev + removed, args.removed)):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon} and {args.removed}.")


if __name__ == "__main__":
    main()
