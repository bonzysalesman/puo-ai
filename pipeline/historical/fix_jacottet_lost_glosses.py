"""Restore Jacottet (1906) glosses that the vocabulary parse split off.

extract_jacottet_vocab.py cut each two-column OCR line into headword/english
pairs at the wrong place, so a gloss often landed in the *next* "entries":
    lentsoe (3)  |  wor + d   ->  lentsoe, "word"
The glosses below were read back from that raw sequence in
historical/jacottet/jacottet_nouns_raw.json (source pages 200-208). Each fix
names the fragment entries it consumes; those are removed (kept in
data/lexicon.removed.json) once the gloss is restored.

Usage:
  python pipeline/historical/fix_jacottet_lost_glosses.py --dry-run
  python pipeline/historical/fix_jacottet_lost_glosses.py
"""
import argparse
import datetime
import json
import os
import shutil

# entry_id: (gloss, noun_class or None, corrected headword or None,
#            fragment headwords consumed, raw evidence)
FIXES = {
    "st_JAC_bed37609": ("word", "3", None, ["wor"], "lentsoe (3) | wor | d  [p.203]"),
    "st_JAC_3c186f48": ("thong", "3", None, ["thon"], "lerapo (3) | thon | g  [p.203]"),
    "st_JAC_005605db": ("hand", "3", None, ["han"], "letsoho (8) | han | d  [p.204]; (8) is OCR for (3)"),
    "st_JAC_4af18b2a": ("stork", "2", "mokotatsie", ["stor"],
                        "mokotatste (2) | stor | k | mekotatsie  [p.206]; headword matches plural"),
    "st_JAC_25ba52d8": ("storks (plural of mokotatsie)", "2", None, [],
                        "mokotatsie (2), mekotatsie, stork  [p.206]"),
    "st_JAC_bec36445": ("girl", "1", None, ["gir"], "moroetsana (1) | gir | l  [p.206]"),
    "st_JAC_0ec34e86": ("girls (plural of moroetsana)", "1", None, [],
                        "moroetsana (1), baroetsana, girl  [p.206]"),
    "st_JAC_8862597e": ("cousin", "1", None, ["cousi"], "motsoala (1) | cousi | n  [p.207]"),
    "st_JAC_b562702f": ("if, if only (variant of hoja)", None, None, [],
                        "hoja, hojane, conj., if, if only  [p.200]"),
    "st_JAC_77dc2aab": ("in the huts (locative plural of ntlo)", "5", None, [],
                        "ntlo (5), matlo, hut (loc. ..., matlung)  [p.208]"),
}
JACOTTET_PREFIX = "st_JAC_"


def _orth(e):
    hs = e.get("headword_sesotho") or []
    return hs[0].get("orthographic", "") if hs else ""


def apply_fixes(lexicon, attestations):
    by_id = {e["entry_id"]: e for e in lexicon}
    attested = {a.get("sense_id") for a in attestations}
    fixed, consumed, notes = [], set(), []
    for eid, (gloss, cls, new_orth, fragments, evidence) in FIXES.items():
        e = by_id.get(eid)
        if e is None:
            notes.append(f"{eid}: not found, skipped")
            continue
        sense = e["senses"][0]
        sense["definition_en"] = gloss
        sense["gloss_source"] = f"Jacottet 1906, recovered from split OCR: {evidence}"
        if cls:
            e.setdefault("morphology", {})["noun_class"] = cls
        if new_orth:
            old = _orth(e)
            e["headword_sesotho"][0]["orthographic"] = new_orth
            if e.get("syllables") == [old]:
                e["syllables"] = [new_orth]
            sense["sesotho_term"] = [new_orth if t == old else t for t in sense.get("sesotho_term", [])]
        fixed.append(eid)
        # Consume the nearest unattested Jacottet fragment entry with that headword.
        for frag in fragments:
            cands = [x for x in lexicon if x["entry_id"].startswith(JACOTTET_PREFIX)
                     and _orth(x) == frag and x["entry_id"] not in consumed
                     and all(len(s.get("definition_en", "").strip()) <= 2 for s in x["senses"])
                     and not any(s["sense_id"] in attested for s in x["senses"])]
            if cands:
                consumed.add(cands[0]["entry_id"])
            else:
                notes.append(f"{eid}: fragment {frag!r} not found")
    removed = [dict(e, removed_reason="jacottet_gloss_fragment") for e in lexicon
               if e["entry_id"] in consumed]
    kept = [e for e in lexicon if e["entry_id"] not in consumed]
    return kept, removed, fixed, notes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--attestations", default="data/attestations.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    with open(args.lexicon, encoding="utf-8") as f:
        lexicon = json.load(f)
    with open(args.attestations, encoding="utf-8") as f:
        attestations = json.load(f)
    kept, removed, fixed, notes = apply_fixes(lexicon, attestations)
    print(f"Glosses restored: {len(fixed)}; fragment entries removed: {len(removed)} "
          f"({', '.join(_orth(e) for e in removed)})")
    for n in notes:
        print("  note:", n)
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(args.lexicon, bdir)
    prev = []
    if os.path.exists(args.removed):
        with open(args.removed, encoding="utf-8") as f:
            prev = json.load(f)
    for obj, path in ((kept, args.lexicon), (prev + removed, args.removed)):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon} and {args.removed}.")


if __name__ == "__main__":
    main()
