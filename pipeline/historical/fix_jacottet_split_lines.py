"""Rebuild Jacottet (1906) entries whose lines the vocabulary parser cut apart.

These lines were never injected: the old inject dropped them because an entry
with the same spelling existed, or they were bare wrapped lines ("or country",
"king"). Each entry below was read from the column OCR of the scan
(historical/jacottet/jacottet_nouns_column_ocr.json) and, where that was
unclear, the page image. Page numbers are the book's.

NEW entries take the entry_id of the staged line they start on. FIXES correct
existing entries that held half of such a line. All other never-injected
Jacottet staged lines are fragments; they are recorded in
data/lexicon.removed.json so inject's known-ID guard keeps them out.

Usage:
  python pipeline/historical/fix_jacottet_split_lines.py [--dry-run]
"""
import argparse
import copy
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "export"))
from fix_jacottet_headwords import _set_headword, pos_list  # noqa: E402

STAGED = "historical/staged/staged_jacottet_final.json"
SOURCE = "Jacottet 1906, rebuilt from split lines; scan "

# entry_id: (headword, gloss, pos, noun_class, page, consumed staged ids)
NEW = {
    "st_JAC_9b7b4332": ("boroba mono o le mong", "ninth", "n.", "6", 198, []),
    "st_JAC_d0fff0b1": ("haboroba mono o le mong", "adv., nine times", "adv.", None, 199, []),
    "st_JAC_c8e38f34": ("ha eno", "adv., in your village or country", "adv.", None, 199, []),
    "st_JAC_f9be7cda": ("ha eso", "adv., in our village or country", "adv.", None, 199, []),
    "st_JAC_e2c568be": ("ha habo", "adv., in his village or country", "adv.", None, 199, []),
    "st_JAC_f2fd0645": ("hare ho", "ka hare ho, prep., in the midst of, between", "prep.", None, 200,
                        ["st_JAC_46702044"]),
    "st_JAC_2b234d52": ("haufi le", "haufi ho, prep., near", "prep.", None, 200, []),
    "st_JAC_a7a68235": ("ho", "prep., to, from", "prep.", None, 200, []),
    "st_JAC_c5e6429f": ("hoba", "hobane (and kahoba, kahobane), conj., because, for (see L. 42, §1)",
                        "conj.", None, 200, []),
    "st_JAC_4c21ff73": ("hoba", "hobane, conj., after (with the subjunctive, see L. 43, §1)",
                        "conj.", None, 200, []),
    "st_JAC_06adc307": ("hole le", "hole ho, prep., far from", "prep.", None, 200, []),
    "st_JAC_6c5bb0a1": ("holimo ho", "holim'a, prep., above, upon, on", "prep.", None, 200, []),
    "st_JAC_025def7e": ("hona joale", "adv., just now", "adv.", None, 200, []),
    "st_JAC_871e1454": ("hore", "conj., that, in order that (with the subjunctive, see L. 43, §1)",
                        "conj.", None, 200, []),
    "st_JAC_db8d6cbd": ("joale ka", "prep., as, just as", "prep.", None, 201, []),
    "st_JAC_0b805f42": ("joale ka ha", "conj., as", "conj.", None, 201, []),
    "st_JAC_5d96eda7": ("joang", "majoang, grass", "n.", "6", 201, []),
    "st_JAC_7c9cb147": ("kae", "? adv., where ?", "adv.", None, 201, []),
    "st_JAC_8273c3e0": ("ke'ng", "? verb part. with int. pron.: what? why? (lit. it is what?)", "part.",
                        None, 202, ["st_JAC_57ea76fa"]),
    "st_JAC_43fa00dc": ("le-Buru", "ma-Buru, Boer", "n.", "3", 202, []),
    "st_JAC_857dc8fc": ("le-Khooa", "ma-Khooa, European", "n.", "3", 203, []),
    "st_JAC_71e16758": ("Le-Sotho", "Basutoland", "n.", "3", 204, []),
    # The printed gloss uses a period slur; the gloss names the people.
    "st_JAC_567fd1e6": ("le-Tebele", "ma-Tebele, an Ndebele (Matabele) person", "n.", "3", 204, []),
    "st_JAC_a5c5d426": ("mohla", "conj., when (see L. 43, §2)", "conj.", None, 205, []),
    "st_JAC_255e4ad7": ("moo ... teng", "conj., where (see L. 43, §2)", "conj.", None, 206, []),
    "st_JAC_b26dfd46": ("morao ho", "prep., after; ka mora', prep., after", "prep.", None, 206,
                        ["st_JAC_1b996146"]),
    "st_JAC_8626bf50": ("mose ho", "prep., on the other side (of a river)", "prep.", None, 207, []),
    "st_JAC_00af7993": ("mo-Sotho", "ba-Sotho, Mosuto", "n.", "1", 207, []),
    "st_JAC_88ffb4a4": ("ngoan'eno", "banab'eno, your brother, your sister", "n.", "1", 207,
                        ["st_JAC_8f531bdc"]),
    "st_JAC_34228192": ("ngoan'eso", "banab'eso, my brother, my sister", "n.", "1", 207,
                        ["st_JAC_f8b286e4"]),
    "st_JAC_444acd80": ("ra-moroetsana", "father of a girl", "n.", "1", 209, []),
    "st_JAC_07d96387": ("tšomo", "litšomo, folktale, story", "n.", "5", 210, []),
}

# Existing entries that held half of a split line.
FIXES = {
    "st_JAC_c384f952": dict(headword="botsoa", gloss="laziness; adj., lazy", noun_class="6",
                            evidence='p.198: "botsoa (6), laziness; adj., lazy"'),
    "st_JAC_2c72f199": dict(gloss="adv., here; ke hona, it is then",
                            evidence='p.200: "hona, adv., here; ke hona, it is then"'),
    "st_JAC_360f4c7a": dict(gloss="verb part., it is (see L. 24, §2); also used as a prep.: by", pos="part.",
                            evidence='p.202: "ke, verb, part., it is (see L. 24, §2): also used as a prep.: by"'),
    "st_JAC_361127aa": dict(headword="khaitseli",
                            gloss="(1 and 5) likhaitseli and bo-khaitseli, brother of a woman, sister of a man",
                            noun_class="1",
                            evidence='p.202: "khaitseli (1 and 5) likhaitseli and bo-khaitseli, brother of a '
                                     'woman, sister of a man"'),
    "st_JAC_40140468": dict(gloss="adv., here; (ka) koano ho, prep., on this side of",
                            evidence='p.202: "koano, adv., here; (ka) koano ho, prep., on this side of"'),
    "st_JAC_5bdac52a": dict(gloss="mapae, cotton blanket", evidence='p.203: "lepae (3) mapae, cotton blanket"'),
    "st_JAC_676af5e6": dict(headword="ngoan'abo", gloss="banab'abo, his brother, his sister", noun_class="1",
                            evidence='p.207: "ngoan\'abo (1) banab\'abo, his brother, his sister"'),
    "st_JAC_9dec7f06": dict(headword="-tšehali", gloss="adj., female", pos="adj.",
                            evidence='"—tšehali, adj., female" (OCR "—t &ehali, ndj.")'),
}
# Existing lexicon entries that are the other half of a fixed line.
FOLD = {"st_JAC_76053cdb": "st_JAC_676af5e6"}   # "brother" | ", his sister"


def _new_entry(eid, headword, gloss, pos, noun_class, page, template):
    e = copy.deepcopy(template) if template else {"entry_id": eid, "headword_english": "", "syllables": [],
                                                  "thesaurus": {"synonyms_en": [], "antonyms_en": [],
                                                                "synonyms_st": [], "antonyms_st": []}}
    e.pop("source", None)
    e["thesaurus"] = {k: list((e.get("thesaurus") or {}).get(k, []))
                      for k in ("synonyms_en", "antonyms_en", "synonyms_st", "antonyms_st")}
    e.update({
        "entry_id": eid, "headword_english": "", "pos": pos_list(pos),
        "headword_sesotho": [{"orthographic": headword, "tone_marked": "", "ipa": "", "tone_pattern": ""}],
        "syllables": [headword],
        "morphology": {"root": headword, "derivation": "Historical Entry (Jacottet 1906)",
                       "noun_class": noun_class or "unknown"},
        "senses": [{"sense_id": f"{eid}_s1", "definition_en": gloss, "sesotho_term": [headword],
                    "gloss_source": SOURCE + f"p.{page}"}],
    })
    return e


def apply(lexicon, removed, staged, attestations=()):
    """Return (lexicon, newly_removed, notes)."""
    known = {e["entry_id"] for e in lexicon} | {e["entry_id"] for e in removed}
    removed_ids = {e["entry_id"] for e in removed}
    attested = {a.get("sense_id") for a in attestations}
    by_id = {e["entry_id"]: e for e in lexicon}
    notes, newly_removed = [], []
    for eid, fx in FIXES.items():
        e = by_id.get(eid)
        if e is None:
            notes.append(f"{eid}: not found")
            continue
        if fx.get("headword"):
            _set_headword(e, fx["headword"])
        s = e["senses"][0]
        s["definition_en"] = fx["gloss"]
        s["gloss_source"] = "Jacottet 1906, corrected from the scan: " + fx["evidence"]
        if fx.get("pos"):
            new_pos = pos_list(fx["pos"])
            key = lambda items: [(p["tag"], p.get("features") or []) for p in items]  # noqa: E731
            # Keep the reviewer's source_tag that fix_jacottet_pos adds later.
            if key(new_pos) != key(e.get("pos", [])):
                e["pos"] = new_pos
        if fx.get("noun_class"):
            e.setdefault("morphology", {})["noun_class"] = fx["noun_class"]
    folded = set()
    for eid, into in FOLD.items():
        e = by_id.get(eid)
        if e is None:
            continue
        if any(s["sense_id"] in attested for s in e["senses"]):
            notes.append(f"{eid}: attested, not folded")
            continue
        folded.add(eid)
        if eid not in removed_ids:
            newly_removed.append(dict(e, removed_reason="jacottet_folded_into_" + into))
    gone = folded | {e["entry_id"] for e in newly_removed}
    lexicon = [e for e in lexicon if e["entry_id"] not in gone]
    added = []
    for eid, (headword, gloss, pos, cls, page, _consumed) in NEW.items():
        if eid in known:
            notes.append(f"{eid}: already known, not added")
            continue
        added.append(_new_entry(eid, headword, gloss, pos, cls, page, staged.get(eid)))
    lexicon = lexicon + added
    # Every other never-injected Jacottet line is a fragment: record it so inject skips it.
    taken = known | {e["entry_id"] for e in added}
    consumed = {c for v in NEW.values() for c in v[5]}
    for eid, e in staged.items():
        if eid not in taken and eid not in removed_ids:
            reason = "jacottet_split_line_consumed" if eid in consumed else "jacottet_fragment_never_injected"
            newly_removed.append(dict(e, removed_reason=reason))
    return lexicon, newly_removed, notes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--attestations", default="data/attestations.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--staged", default=STAGED)
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon, removed = load(args.lexicon), load(args.removed)
    staged = {e["entry_id"]: e for e in load(args.staged) if e.get("entry_id")}
    before = len(lexicon)
    lexicon, newly_removed, notes = apply(lexicon, removed, staged, load(args.attestations))
    reasons = {}
    for e in newly_removed:
        reasons[e["removed_reason"]] = reasons.get(e["removed_reason"], 0) + 1
    print(f"Lexicon {before} -> {len(lexicon)}; fixed {len(FIXES)}; recorded as removed: {reasons}")
    for n in notes:
        print("  note:", n)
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
