"""Repair Paroz (1946) vocabulary lines that the parser split into fake entries.

A wrapped line was parsed as an entry of its own, its first word taken as the
headword: "chésa ... [from hé cha," + "to burn]" became an entry "to". The raw
lines are in historical/paroz/paroz_vocab_raw.json; each fix below quotes the
line pair it was read from.

APPEND finishes the gloss of the entry the line belongs to. NEW adds the three
real entries that were hidden in such lines. The remaining never-injected
Paroz staged rows (the book's grammar index: "Adjectives (possessive), 16: 1-4")
and the consumed fragments are recorded in data/lexicon.removed.json so
inject's known-ID guard keeps them out.

Usage:
  python pipeline/historical/fix_paroz_split_lines.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "export"))
from fix_jacottet_headwords import pos_list  # noqa: E402

STAGED = "historical/staged/staged_paroz_final.json"
SOURCE = "Paroz 1946, wrapped line re-attached from paroz_vocab_raw.json: "


def _reread(sense):
    """True when fix_paroz_misread_headwords has re-read this gloss from the page image."""
    return str(sense.get("gloss_source", "")).startswith("Paroz 1946, re-read from the page image")

# host entry_id: (text appended to its gloss, POS fix or None, fragment staged id, raw line pair)
APPEND = {
    "st_PAR_90dc7d83": ("to herd [from hé aldha]", "v. t.", "st_PAR_7dbc23a3",
                        "alésa (aldsitse) v.t., to take to grazing grounds, | to herd [ from hé aldha]"),
    "st_PAR_bddb0cbc": ("[from —ngdé, one]", None, "st_PAR_ea58e35d",
                        "bdnngéé (no plur.) n. cl.6, oneness, unity ; ka bonngéé, adv., one by one | "
                        "[from —ngdé, one]"),
    "st_PAR_d0cdc535": ("to burn]", "v. t.", "st_PAR_77ee17b9",
                        "chésa (chésitse) v.t., to burn (something), to be hot [from hé cha, | to burn]"),
    "st_PAR_34659111": ("in the midst of, among", None, "st_PAR_78864743",
                        "haré, kaharé, adv., in the middle ; har'a, ka har'a, ka haré h6, prep., | "
                        "in the midst of, among"),
    "st_PAR_34cedf0e": ("to run away]", None, "st_PAR_519ce677",
                        "emdéngala (mé-) n. cl. 2, deserter, lazy person [from /dé ngala, to sulk, | to run away]"),
    "st_PAR_4e114e71": ("to carry on the head]", "v. t.", "st_PAR_5487ab44",
                        "r0ésa (rdésitse) v.tt., to put upon somebody's head [from hé réaa. | to carry on the head]"),
    "st_PAR_85175f7b": ("on a stick]", None, "st_PAR_c87a31e3",
                        "stikokotlélo (i—) n. cl.4, walking stick [from 6 ikékétléla, to lean | on a stick]"),
    "st_PAR_fe5b2dd1": ("ka thoko hé, prep., beside", None, "st_PAR_fc816f44",
                        "thoko (ma—) n. cl.5 and 3, side ; ... thakd ha, | ka thoko hé, prep., beside"),
    "st_PAR_bb6cf5a7": ("to come]", "v. t.", "st_PAR_11e528be",
                        "tlésa (tlésitse) v.t., to take away, to remove [invers. caus. of hé tla, | to come]"),
    "st_PAR_8788409d": ("of hé utloa]", "v.n.", "st_PAR_56b4b800",
                        "utléahala (utldahetsé) v.i., to be heard, to be comprehensible [stat. | of hé utloa]"),
    # "Rapélé" is OCR for kapélé (the book also has "kapélé, see pélé").
    "st_PAR_088f0c74": ("in front of, before ; kapélé, adv., quickly, soon, early", None, "st_PAR_4be909ec",
                        "pélé, adv., in front, before ; ... ka pél'a, prep., | "
                        "in front of, before ; Rapélé, adv., quickly, soon, early"),
}
# The ngoan'eso line also loses its closing "bana babo)" to OCR ("bana babes").
REPLACE = {
    "st_PAR_2aa47a6b": ("ngéan'eso, ngdan'eno, ngdan'abo (bana beso, bana beno, bana babo) n. cl.1, "
                        "my, your, his brother, my, your, her sister", "n.", "st_PAR_f3cd08e1",
                        "ngéan'eso, ngdan'eno, ngdan'abo (bana beso, bana beno, bana babes | "
                        "n. cl.1, my, your, his brother, my, your, her sister"),
}
# entry_id of the staged line: (headword, gloss, POS, raw line)
NEW = {
    "st_PAR_d5290fc0": ("jarete", "cl.5, garden [A. jaart]", "n.", ". Jarete (li-) n. cl.5, garden [A. jaart]"),
    "st_PAR_3e298256": ("ké", "pron., I", "pron.", "' ké, pron., I"),
    "st_PAR_c8dc0fe5": ("Musisi", "Babusisi, cl.1, Resident Commissioner", "n.",
                        "' Musisi (Babusisi) n. cl.1, Resident Commissioner"),
}


def _new_entry(eid, headword, gloss, pos, raw):
    return {
        "entry_id": eid, "headword_english": "", "pos": pos_list(pos),
        "headword_sesotho": [{"orthographic": headword, "tone_marked": "", "ipa": "", "tone_pattern": ""}],
        "syllables": [headword],
        "morphology": {"root": headword, "derivation": "Historical Entry (Paroz 1946)", "noun_class": "unknown"},
        "senses": [{"sense_id": f"{eid}_s1", "definition_en": gloss, "sesotho_term": [headword],
                    "gloss_source": f"Paroz 1946, rebuilt from a split line: {raw}"}],
        "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []},
    }


def apply(lexicon, removed, staged):
    """Return (lexicon, newly_removed, notes). Safe to re-run."""
    known = {e["entry_id"] for e in lexicon} | {e["entry_id"] for e in removed}
    removed_ids = {e["entry_id"] for e in removed}
    by_id = {e["entry_id"]: e for e in lexicon}
    # A NEW id that the old inject left malformed (". Jarete ..." had no
    # headword; "' ké ..." had the apostrophe alone) is rebuilt from the
    # printed line below.
    def _malformed(e):
        hs = e.get("headword_sesotho") or []
        if not hs:
            return True
        hw = (hs[0].get("orthographic") or "").strip()
        return hw in ("", "’", "'", ".")
    malformed = {eid for eid in NEW if eid in by_id and _malformed(by_id[eid])}
    if malformed:
        lexicon = [e for e in lexicon if e["entry_id"] not in malformed]
        known -= malformed
        by_id = {e["entry_id"]: e for e in lexicon}
    notes, consumed = [], set()
    for eid, (text, pos, frag, raw) in APPEND.items():
        e = by_id.get(eid)
        if e is None:
            notes.append(f"{eid}: not found")
            continue
        s = e["senses"][0]
        if not _reread(s) and not s["definition_en"].rstrip().endswith(text):
            s["definition_en"] = s["definition_en"].rstrip() + " " + text
            s["gloss_source"] = SOURCE + raw
        if pos:
            new_pos = pos_list(pos)
            key = lambda items: [(p["tag"], p.get("features") or []) for p in items]  # noqa: E731
            if key(new_pos) != key(e.get("pos", [])):
                e["pos"] = new_pos
        consumed.add(frag)
    for eid, (gloss, pos, frag, raw) in REPLACE.items():
        e = by_id.get(eid)
        if e is None:
            notes.append(f"{eid}: not found")
            continue
        if not _reread(e["senses"][0]):
            e["senses"][0]["definition_en"] = gloss
            e["senses"][0]["gloss_source"] = SOURCE + raw
        new_pos = pos_list(pos)
        key = lambda items: [(p["tag"], p.get("features") or []) for p in items]  # noqa: E731
        if key(new_pos) != key(e.get("pos", [])):
            e["pos"] = new_pos
        consumed.add(frag)
    added = [_new_entry(eid, *spec) for eid, spec in NEW.items() if eid not in known]
    taken = known | {e["entry_id"] for e in added}
    newly_removed = []
    for eid, e in staged.items():
        if eid not in taken and eid not in removed_ids:
            reason = "paroz_split_line_consumed" if eid in consumed else "paroz_index_or_fragment_never_injected"
            newly_removed.append(dict(e, removed_reason=reason))
    return lexicon + added, newly_removed, notes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--staged", default=STAGED)
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon, removed = load(args.lexicon), load(args.removed)
    staged = {e["entry_id"]: e for e in load(args.staged) if e.get("entry_id")}
    before = len(lexicon)
    lexicon, newly_removed, notes = apply(lexicon, removed, staged)
    reasons = {}
    for e in newly_removed:
        reasons[e["removed_reason"]] = reasons.get(e["removed_reason"], 0) + 1
    print(f"Lexicon {before} -> {len(lexicon)}; glosses finished {len(APPEND) + len(REPLACE)}; "
          f"recorded as removed: {reasons}")
    for n in notes:
        print("  note:", n)
    for e in newly_removed:
        print(f"    {e['removed_reason'][:22]:22} {e['senses'][0]['definition_en'][:60] if e.get('senses') else ''}")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(args.lexicon, bdir)
    for obj, path in ((lexicon, args.lexicon), (removed + newly_removed, args.removed)):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon} and {args.removed}.")


if __name__ == "__main__":
    main()
