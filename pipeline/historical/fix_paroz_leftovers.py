"""Clean up Paroz (1946) entries that are not dictionary words.

These were injected before the split-line cleanup (fix_paroz_split_lines.py),
so its known-ID records never covered them. Each was read against its raw
line in historical/paroz/paroz_vocab_raw.json and the line before it:

- APPEND: the wrapped end of the previous entry's line ("[from hé hloka,
  to want, to need]"). The text goes back onto that entry's gloss and the
  fragment is recorded as removed.
- INDEX: rows of the book's grammar index ("Abbreviations, 30 : 3-5"),
  removed.
- XREF: "kapélé, see pélé" cross-references. Each points at an entry that
  carries the word in its own gloss; they are recorded as removed with the
  pointer kept in the removed record.
- FIX: two real entries whose headword was misread.

Removed entries go to data/lexicon.removed.json with a removed_reason, so
inject's known-ID guard keeps them out. None has attestations. Safe to re-run:
glosses that fix_paroz_misread_headwords re-read from the page image are left
alone.

Usage:
  python pipeline/historical/fix_paroz_leftovers.py [--dry-run]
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

SOURCE = "Paroz 1946, wrapped line re-attached from paroz_vocab_raw.json: "


def _reread(sense):
    """True when fix_paroz_misread_headwords has re-read this gloss from the page image."""
    return str(sense.get("gloss_source", "")).startswith("Paroz 1946, re-read from the page image")

# fragment entry_id: (host entry_id, text appended to the host's gloss)
APPEND = {
    "st_PAR_3de13e15": ("st_PAR_6391190f", "[pass. of hé baba]"),
    "st_PAR_0f15971b": ("st_PAR_df30bfe5", "violent, brave, sharp"),
    "st_PAR_dcde6208": ("st_PAR_4a265ed4", "[from hé hloka, to want, to need]"),
    "st_PAR_44b44e65": ("st_PAR_c0b8a415", "well, at ease]"),
    "st_PAR_44eab959": ("st_PAR_f816d091", "head and néld, easy, soft ; léhlohdndld, luck, blessing]"),
    "st_PAR_5feaabf5": ("st_PAR_40ea5f29", "bona, to see)"),
    "st_PAR_19e28e2a": ("st_PAR_426ded50", "thala]"),
    "st_PAR_b7eb634a": ("st_PAR_0ced34e8", "nolo, soft]"),
    "st_PAR_c9b84d0f": ("st_PAR_d6c584fe", 'meaning of "nothing"'),
    "st_PAR_d47ce71a": ("st_PAR_232ab362", "plur. Lumélang! Good day!"),
    "st_PAR_fcc083e4": ("st_PAR_ff227793", "mohla, time, epoch]"),
    "st_PAR_d6e702fc": ("st_PAR_98d449bd", "old]"),
    "st_PAR_53ce1e21": ("st_PAR_f4e723ea", "direction of"),
    "st_PAR_4a6abf93": ("st_PAR_ae6a53a2", "—hélé, old]"),
    "st_PAR_e3118717": ("st_PAR_9c8b8b7f", "married (by a man)"),
    "st_PAR_cd2cde39": ("st_PAR_65f4b2a6", "disperse]"),
    "st_PAR_64795265": ("st_PAR_4256ca56", "alike]"),
    "st_PAR_9e6d1250": ("st_PAR_ee6eac5c", "under, below"),
    "st_PAR_08942292": ("st_PAR_149596c4", "oneself]"),
    "st_PAR_8e3adcde": ("st_PAR_29e5348c", "[dir. of hd t&dana]"),
    "st_PAR_062a9d91": ("st_PAR_766a8584", "go out]"),
    # Wrapped lines the image re-read (fix_paroz_misread_headwords) already puts on the host.
    "st_PAR_d63ed692": ("st_PAR_c408bf1e", "conj., after (with the subjunctive) [from hō ba, to be]"),
    "st_PAR_2382e1dc": ("st_PAR_55edce35", "prep., behind, after"),
}
# Grammar index at the end of the book (raw lines 1083-1151 of the staged batch).
INDEX = {
    "st_PAR_73671f6f", "st_PAR_59f43f6f", "st_PAR_33edcdbf", "st_PAR_58b66ece", "st_PAR_419e473c",
    "st_PAR_dae23341", "st_PAR_47ea2764", "st_PAR_007afdcb", "st_PAR_25dc8dee", "st_PAR_b5058a53",
    "st_PAR_d924fd28", "st_PAR_995785f5", "st_PAR_5386ee59", "st_PAR_cecb5164", "st_PAR_94f853ae",
    "st_PAR_3c06dd40", "st_PAR_77617918", "st_PAR_7aa6c2a8", "st_PAR_3799dc13", "st_PAR_636d8c19",
    "st_PAR_ac57fed1", "st_PAR_b938123b", "st_PAR_1b4c69b6", "st_PAR_06a765df", "st_PAR_e0f87194",
    "st_PAR_37392206", "st_PAR_96c63cb1", "st_PAR_4dc288f9", "st_PAR_ff52130c", "st_PAR_0d661518",
    "st_PAR_772af187", "st_PAR_28bcbe90",
}
XREF = {
    "st_PAR_0d1120de", "st_PAR_73bae909", "st_PAR_fdebb4f0", "st_PAR_bce3dc78", "st_PAR_0a34d60d",
    "st_PAR_307c8c79", "st_PAR_6492d678", "st_PAR_e94ee30c", "st_PAR_e58a9ca1", "st_PAR_e8e6df1f",
    "st_PAR_1cd321df", "st_PAR_bc56c29d", "st_PAR_d6866a5d", "st_PAR_cb049c02", "st_PAR_6b3a8bef",
    "st_PAR_20dc7e88", "st_PAR_1c666d1e", "st_PAR_4b30ca5a", "st_PAR_a4eb332b", "st_PAR_036d26ae",
    "st_PAR_003ec1cd", "st_PAR_1c1f217c", "st_PAR_a2dc8f7b", "st_PAR_4625e1a4",
}
# entry_id: (headword, gloss, POS, raw line). "R" is the scan's reading of k.
FIX = {
    "st_PAR_03bc8fc5": ("khona", "in verb. loc. é ka khona, it must be (F. il faut que)", "v. phrase",
                        "Rhona, in verb. loc. é ka khéna, it must be (F. il faut que)"),
    "st_PAR_94f49cb2": ("-tônana", "very large, huge", "adj.", "—tdnana, very large, huge"),
}
REASON = {"append": "paroz_split_line_consumed", "index": "paroz_grammar_index",
          "xref": "paroz_cross_reference"}


def apply(lexicon, raw_line_of=None):
    """Return (lexicon, newly_removed, notes)."""
    by_id = {e["entry_id"]: e for e in lexicon}
    raw_line_of = raw_line_of or {}
    notes, drop = [], {}
    for frag, (host_id, text) in APPEND.items():
        host = by_id.get(host_id)
        if host is None:
            if frag in by_id:  # keep the fragment rather than lose its text
                notes.append(f"{host_id}: host not found; kept {frag}")
            continue
        s = host["senses"][-1]
        if not _reread(s) and not s["definition_en"].rstrip().endswith(text):
            s["definition_en"] = s["definition_en"].rstrip() + " " + text
            s["gloss_source"] = SOURCE + " | ".join(
                x for x in (raw_line_of.get(host_id), raw_line_of.get(frag)) if x)
        drop[frag] = "append"
    drop.update({eid: "index" for eid in INDEX})
    drop.update({eid: "xref" for eid in XREF})
    for eid, (headword, gloss, pos, raw) in FIX.items():
        e = by_id.get(eid)
        if e is None or _reread(e["senses"][0]):
            continue
        e["headword_sesotho"][0]["orthographic"] = headword
        e["syllables"] = [headword]
        e["morphology"]["root"] = headword
        e["pos"] = pos_list(pos)
        e["senses"][0].update(definition_en=gloss, sesotho_term=[headword],
                              gloss_source=f"Paroz 1946, headword re-read from the raw line: {raw}")
    newly_removed = [dict(e, removed_reason=REASON[drop[e["entry_id"]]])
                     for e in lexicon if e["entry_id"] in drop]
    return [e for e in lexicon if e["entry_id"] not in drop], newly_removed, notes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--raw", default="historical/paroz/paroz_vocab_raw.json")
    p.add_argument("--staged", default="historical/staged/staged_paroz_final.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon, removed = load(args.lexicon), load(args.removed)
    line_of = {s["entry_id"]: r["_raw"] for s, r in zip(load(args.staged), load(args.raw)) if s.get("entry_id")}
    before = len(lexicon)
    lexicon, newly_removed, notes = apply(lexicon, line_of)
    reasons = {}
    for e in newly_removed:
        reasons[e["removed_reason"]] = reasons.get(e["removed_reason"], 0) + 1
    print(f"Lexicon {before} -> {len(lexicon)}; removed: {reasons}")
    for n in notes:
        print("  note:", n)
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(args.lexicon, bdir)
    shutil.copy2(args.removed, bdir)
    for obj, path in ((lexicon, args.lexicon), (removed + newly_removed, args.removed)):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon} and {args.removed}.")


if __name__ == "__main__":
    main()
