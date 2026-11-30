"""Repair Jacottet (1906) noun-vocabulary entries found by the column-OCR audit.

The column re-OCR (historical/jacottet/jacottet_nouns_column_ocr.json) groups
each printed entry with its wrapped lines. Comparing it with the lexicon
showed what the first vocabulary parse got wrong; every line below was read
against the page images of the scan (Internet Archive
"practicalmethodt00jacorich", book pp. 198-210):

- FIX: glosses cut off at a wrapped line ("bohlale , wisdom," for "wisdom,
  cunning; adj., wise, cunning"), headwords misread or taken from the plural
  ("mantsoe" for lentsoe, "serolo" for seroto), and fragment entries whose
  real entry line was lost ("fe" + "w" was all that was left of "—nyenyane,
  adj., small, little, few"): those are rebuilt in place as that entry.
- RESTORE: real entries that the parse split at the first word ("ka" +
  "mehla, adv., always") and that were recorded as never-injected fragments.
- NEW: entry lines the parse dropped altogether (mostly headwords that start
  with an apostrophe or dash: 'muso, 'nete, —ne).
- DROP: wrapped-line fragments still in the lexicon ("ning", "middl"/"e").
  Each names the entry whose gloss now holds its text; the test checks it.

Every Jacottet sense gloss also loses the stray ", " the parse left in front
(", adv., softly" -> "adv., softly").

Removed entries go to data/lexicon.removed.json so inject leaves them out.
Safe to re-run.

Usage:
  python pipeline/historical/fix_jacottet_column_audit.py [--dry-run]
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "export"))
from fix_jacottet_headwords import _set_headword, pos_list  # noqa: E402
from fix_jacottet_split_lines import _new_entry  # noqa: E402

SOURCE = "Jacottet 1906, checked against the column OCR and the page scan, p.{}"

# entry_id: (headword or None to keep, gloss, POS or None to keep, noun class or None, book page)
FIX = {
    # cut-off glosses
    "st_JAC_f8dc0b53": (None, "wisdom, cunning; adj., wise, cunning", None, None, 198),   # bohlale
    "st_JAC_d42c8ca9": (None, "weight, heaviness; adj., heavy", None, None, 198),         # boima
    "st_JAC_da3ebca2": (None, "oneness; ka bonngoe, adv., one by one", None, None, 198),  # bonngoe
    "st_JAC_11cb1ff2": (None, "wilfulness; ka boomo, adv., wilfully", None, None, 198),   # boomo
    "st_JAC_e7a0aeba": ("boroba meno e le 'meli", "eighth", None, "6", 198),
    "st_JAC_ce98c3e1": (None, "eaba, ebile, ekaba, etlaba, ekabeba, etc., verb. conj., and then "
                        "(see L. 41, §3)", "conj.", None, 199),                             # eba
    "st_JAC_a6351a94": (None, "eare, eitse, enere, etlare, etlere, etc., verb. conj., when, whereas "
                        "(see L. 42, §3)", "conj.", None, 199),                             # ere
    "st_JAC_28df8c88": (None, "conj., when, if, as (see L. 42, §1)", "conj.", None, 199),  # ha
    "st_JAC_1ad2e410": (None, "kahare, adv., in the middle", None, None, 200),             # hare
    "st_JAC_be5216b4": ("har'a", "ka har'a, prep., in the midst of, between", "prep.", "unknown", 200),
    "st_JAC_c5aedbb7": (None, "kahohle, adv., everywhere", "adv.", None, 200),             # hohle
    "st_JAC_303c4888": (None, "hojane, conj., if, if only (see L. 42, §1)", "conj.", None, 200),  # hoja
    "st_JAC_57bbb499": (None, "kahosele, adv., somewhere else, of a different kind", "adv.", None, 200),
    "st_JAC_6f4ad5c0": ("kale ka", "adj. with prep., such as", "adj.", None, 201),
    "st_JAC_a00b7b5b": (None, "likhutsana, orphan", None, None, 202),                     # khutsana
    "st_JAC_adbbfa58": (None, "masoba, hole (through a thing)", None, None, 204),         # lesoba
    "st_JAC_f4e1526f": (None, "masaka, cattle kraal", None, None, 204),                   # lesaka
    "st_JAC_a4eb9a39": (None, "evening, dusk; ka shoalane, adv., at dusk", None, None, 210),  # shoalane
    "st_JAC_0aa5c687": (None, "lifate, tree, pole", None, None, 208),                     # sefate
    "st_JAC_5a5c1642": (None, "lifatjana, little plank", None, None, 208),                # sefatjana
    "st_JAC_519eccf5": (None, "melomo, mouth, lip", None, None, 206),                     # molomo
    "st_JAC_de756819": (None, "lichelete, for., money", None, None, 199),                 # chelete
    # misread headwords, or the plural taken as the headword
    "st_JAC_1355b072": ("-be", "adj., bad, ugly", "adj.", "unknown", 198),
    "st_JAC_eaa08b34": (None, "int., no", "interj.", "unknown", 199),                     # che
    "st_JAC_ad7f8b79": (None, "int., yes", "interj.", "unknown", 199),                    # e
    "st_JAC_7236b41b": ("-fubelu", "(fem., -fubetsoana), adj., red", "adj.", "unknown", 199),
    "st_JAC_9bae1896": ("lentsoe", "mantsoe, voice, word", None, "3", 203),
    "st_JAC_2868f71b": ("lerapo", "marapo, leather thong", None, "3", 203),
    "st_JAC_c1552042": ("lerumo", "marumo, assegai, spear", None, "3", 203),
    "st_JAC_9783e74c": ("letsoai", "salt", None, "3", 204),
    "st_JAC_ca451672": ("letša", "matša, lake, pool", None, "3", 204),
    "st_JAC_07f3aff2": ("letsoho", "matsoho, arm, hand", None, "3", 204),
    "st_JAC_c972964d": ("'mamolangoane", "bo-'mamolangoane, secretary bird", None, "1", 204),
    "st_JAC_ecb62cdb": ("'mangoane", "bo-'mangoane, maternal aunt", "n.", "1", 204),
    "st_JAC_e1e99d6c": ("'mankhane", "bo-'mankhane, bat", "n.", "1", 204),
    "st_JAC_5fc4a856": ("'methe", "mebethe, for., muid, grain bag", "n.", "2", 205),
    "st_JAC_dad2251c": (None, "bara, son", None, "1", 206),                               # mora
    "st_JAC_e08db72b": ("moromuoa", "baromuoa, messenger", "n.", "1", 207),
    "st_JAC_9d22ea7f": ("'muelli", "babuelli, advocate, intercessor", "n.", "1", 207),
    "st_JAC_1301eac0": ("'musisi", "babusisi, Resident Commissioner", "n.", "1", 207),
    "st_JAC_7c24ca9e": ("notši", "linotši, bee, honey", None, "5", 208),
    "st_JAC_ff47b7a2": ("-nyenyane", "adj., small, little, few", "adj.", "unknown", 208),
    "st_JAC_5aa156a2": ("patsi", "lipatsi, fire wood (for smoking)", None, "5", 208),
    "st_JAC_858b07ac": ("phirimana", "evening; ka phirimana, adv., after sunset", None, "5", 208),
    "st_JAC_035364ee": ("phoofolo", "liphoofolo, animal, game", "n.", "5", 208),
    "st_JAC_8ce3155d": ("ra-mohlankana", "father of a young man", "n.", "1", 208),
    "st_JAC_b6a400d4": (None, "linotlolo, key, lock", None, "4", 209),                    # senotlolo
    "st_JAC_e775d9a9": (None, "lira, enemy", None, "4", 209),                             # sera
    "st_JAC_5dc7bde3": ("seroto", "liroto, grass basket", None, "4", 209),
    "st_JAC_e434c379": ("-sesanyane", "adj., thin (also -sesane)", "adj.", "unknown", 209),
    "st_JAC_b224071a": ("se-Sotho", "Sesuto", "n.", "4", 209),
    "st_JAC_c51d0d2a": ("setene", "litene, for., brick", None, "4", 209),                 # "selene"
    "st_JAC_33a7dee2": (None, "lisepa, for., soap", None, "4", 209),                      # sesepa
    "st_JAC_9fe7b2a3": (None, "lithuhlo, giraffe", None, "4", 210),                       # thuhlo
    "st_JAC_973329f4": ("-tala", "(fem., -talana), adj., green", "adj.", "unknown", 210),
    "st_JAC_414b5a1a": ("-tala", "adj., fresh, raw", "adj.", "unknown", 210),
    "st_JAC_6a1dd8e8": ("tšimo", "masimo, field, garden", "n.", "5", 210),
    "st_JAC_3d4a5f83": ("-tšo", "(fem., -tšoana), adj., black", "adj.", "unknown", 210),
    "st_JAC_1b8316a9": ("tlou", "litlou, elephant", None, "5", 210),
}

# Removed as never-injected fragments, but real entries. entry_id: (headword, gloss, POS, page)
RESTORE = {
    "st_JAC_4209933f": ("ha", "prep., at (followed by a possessive pronoun; see L. 16, §5)", "prep.", 199),
    "st_JAC_2cdb7c77": ("ka ha", "conj., as, inasmuch as", "conj.", 201),
    "st_JAC_c62d4332": ("ka ... ka", "adj. with prep., as big as", "adj.", 201),
    "st_JAC_b3f648b4": ("ka mehla", "adv., always", "adv.", 201),
    "st_JAC_19091a39": ("ka ntle ho", "prep., outside of", "prep.", 201),
    "st_JAC_7a9f55c9": ("ka nga ho", "prep., in the direction of (ka nga is also followed by the locative)",
                        "prep.", 201),
    "st_JAC_ab919122": ("ka pele ho", "prep., in front of, before", "prep.", 201),
    "st_JAC_27c9a862": ("ka re", "verb. part. signifying vainly (see L. 41, §3)", "part.", 201),
    "st_JAC_85dffbae": ("ka tlase ho", "ka tlas'a, prep., under, below", "prep.", 201),
    "st_JAC_242f1bd8": ("mola", "adv., there, yonder", "adv.", 206),
    "st_JAC_c1eaea86": ("mono", "meno, finger", "n.", 206),
    "st_JAC_17e4001b": ("pele ho", "prep., before", "prep.", 208),
    "st_JAC_806492fe": ("tlase ho", "prep., under, below", "prep.", 210),
    "st_JAC_95b9a2b9": ("tšepo", "trust, confidence", "n.", 210),
}
# Lines the parse dropped. (headword, gloss, POS, noun class, page)
NEW = [
    ("isao", "adv., next year", "adv.", None, 201),
    ("'me", "conj., and", "conj.", None, 205),
    ("'mè", "bo-'mè, my mother", "n.", "1", 205),
    ("'meri", "limmeri, for., mare", "n.", "2", 205),
    ("'Mesa", "April", "n.", "2", 205),
    ("'moleli", "baboleli, evangelist", "n.", "1", 206),
    ("'muso", "mebuso, government", "n.", "2", 207),
    ("'nake", "bo-'nake, my dear", "n.", "1", 207),
    ("-ne", "adj., four", "adj.", None, 207),
    ("'nete", "linnete, truth; ka 'nete, adv., truly, indeed", "n.", "5", 207),
    ("'notši", "(or inotši), adj., alone", "adj.", None, 208),
    ("'nyeo", "bo-'nyeo, so and so", "n.", "1", 208),
    ("-tona", "adj., masculine, male", "adj.", None, 210),
]
# Fragment entry_id: entry whose gloss holds its text (None: an orphan word).
DROP = {
    "st_JAC_44d7bd74": "st_JAC_f8dc0b53",  # ning ; adj., wise, cunning -> bohlale
    "st_JAC_8e9f7e24": "st_JAC_d42c8ca9",  # ness ; adj., heavy -> boima
    "st_JAC_d21950d5": "st_JAC_da3ebca2",  # nngoe , adv., one by one -> bonngoe
    "st_JAC_6747f30f": "st_JAC_11cb1ff2",  # mo , adv., wilfully -> boomo
    "st_JAC_3018ded5": "st_JAC_9b7b4332",  # nint|h -> boroba mono o le mong, ninth
    "st_JAC_1462e00d": "st_JAC_9c0e2cbe",  # midnigh|t -> bosiu
    "st_JAC_641ac3c5": "st_JAC_de756819",  # ne|y -> chelete, money
    "st_JAC_93016d08": "st_JAC_ce98c3e1",  # ckabeba, etc., verb conj. -> eba
    "st_JAC_8b1bdcb5": "st_JAC_a6351a94",  # etlere, etc., verb. conj. -> ere
    "st_JAC_81b8608e": "st_JAC_a6351a94",  # when (see L. 42 §3) -> ere
    "st_JAC_5403cef5": "st_JAC_53d15f88",  # dow|n -> fatše
    "st_JAC_7ef1bc5f": "st_JAC_4209933f",  # possessive pronoun ; see -> ha, prep.
    "st_JAC_f42244a5": "st_JAC_1ad2e410",  # middl|e -> hare
    "st_JAC_12a55312": "st_JAC_be5216b4",  # midst between -> har'a
    "st_JAC_5b41cc57": "st_JAC_c5aedbb7",  # wher|e -> hohle
    "st_JAC_9a5e44e7": "st_JAC_06adc307",  # fro|m -> hole le
    "st_JAC_6d7092ab": "st_JAC_6c5bb0a1",  # lim'a, upon, on -> holimo ho
    "st_JAC_099b6069": "st_JAC_871e1454",  # that (with the subj. -> hore
    "st_JAC_f59dad3e": "st_JAC_57bbb499",  # where of a different -> hosele
    "st_JAC_ce00da1d": "st_JAC_57bbb499",  # kin|d -> hosele
    "st_JAC_4622dd3b": "st_JAC_c62d4332",  # big as -> ka ... ka
    "st_JAC_21fbe0ca": "st_JAC_b26dfd46",  # afte|r -> morao ho
    "st_JAC_a740cdf3": "st_JAC_7a9f55c9",  # tion of (ka nga is also -> ka nga ho
    "st_JAC_22e0b36c": "st_JAC_7a9f55c9",  # followed by the locative) -> ka nga ho
    "st_JAC_854cc6b0": "st_JAC_ab919122",  # befor|e -> ka pele ho
    "st_JAC_807ea039": "st_JAC_27c9a862",  # vainly (see L. 41, §3) -> ka re
    "st_JAC_7edda80d": "st_JAC_85dffbae",  # under , below -> ka tlase ho
    "st_JAC_0ac8de86": "st_JAC_361127aa",  # ma|n -> khaitseli, sister of a man
    "st_JAC_a00713fd": "st_JAC_857dc8fc",  # ropea|n -> le-Khooa, European
    "st_JAC_8882c148": "st_JAC_567fd1e6",  # Kafti|r -> le-Tebele
    "st_JAC_178dc907": "st_JAC_adbbfa58",  # hol|e -> lesoba
    "st_JAC_94c33ac0": None,               # fla|t: no entry on the page ends in it
    "st_JAC_54ce95f7": "st_JAC_c972964d",  # hir|d -> 'mamolangoane, secretary bird
    "st_JAC_5b2da559": "st_JAC_519eccf5",  # li|p -> molomo
    "st_JAC_88f2853b": "st_JAC_23f4b167",  # me|r -> molopolli, redeemer
    "st_JAC_103a20de": "st_JAC_e08db72b",  # senge|r -> moromuoa
    "st_JAC_fc568b60": "st_JAC_8626bf50",  # side (of a river) -> mose ho
    "st_JAC_94281fbd": "st_JAC_00af7993",  # sut|o -> mo-Sotho, Mosuto
    "st_JAC_4b14f53a": "st_JAC_676af5e6",  # hi|s -> ngoan'abo, his brother
    "st_JAC_20a72861": "st_JAC_858b07ac",  # phirimana, adv., after sunset -> phirimana
    "st_JAC_90261a9e": "st_JAC_444acd80",  # gi|l -> ra-moroetsana, father of a girl
    "st_JAC_1eb57283": "st_JAC_0aa5c687",  # tree , pole. -> sefate
}
DROP_REASON = "jacottet_split_line_consumed"
ORPHAN_REASON = "jacottet_gloss_fragment"


def new_id(headword, page):
    return "st_JAC_" + hashlib.md5(f"jacottet column audit {headword} {page}".encode()).hexdigest()[:8]


def _strip_lead(text):
    out = re.sub(r"^[\s,;:]+", "", text)
    return out or text


def apply(lexicon, removed, attestations=()):
    """Return (lexicon, removed, newly_removed, notes, n_restored, n_added).

    `attestations` (a list) is edited in place. Safe to re-run."""
    fixes = FIX
    by_id = {e["entry_id"]: e for e in lexicon}
    removed_by_id = {e["entry_id"]: e for e in removed}
    notes = []
    template = next((e for e in lexicon if e["entry_id"].startswith("st_JAC_")), None)

    def set_entry(e, headword, gloss, pos, noun_class, page):
        if headword and e["headword_sesotho"][0]["orthographic"] != headword:
            _set_headword(e, headword)
            e["morphology"]["root"] = headword
        s = next((s for s in e["senses"] if s["sense_id"].startswith(e["entry_id"])), e["senses"][0])
        if s["definition_en"] != gloss:
            s["definition_en"] = gloss
            s["gloss_source"] = SOURCE.format(page)
        if pos:
            e["pos"] = pos_list(pos)
        if noun_class:
            e["morphology"]["noun_class"] = noun_class

    for eid, spec in fixes.items():
        e = by_id.get(eid)
        if e is None:
            notes.append(f"{eid}: not in lexicon")
            continue
        set_entry(e, *spec)

    restored = []
    for eid, (headword, gloss, pos, page) in RESTORE.items():
        if eid in by_id:
            continue
        rec = removed_by_id.get(eid)
        if rec is None:
            notes.append(f"{eid}: not in removed")
            continue
        e = _new_entry(eid, headword, gloss, pos, None, page, rec)
        e["senses"][0]["gloss_source"] = SOURCE.format(page)
        restored.append(e)
        by_id[eid] = e
    removed = [e for e in removed if e["entry_id"] not in {r["entry_id"] for r in restored}]

    added = []
    for headword, gloss, pos, noun_class, page in NEW:
        eid = new_id(headword, page)
        if eid in by_id:
            continue
        e = _new_entry(eid, headword, gloss, pos, noun_class, page, template)
        e["senses"][0]["gloss_source"] = SOURCE.format(page)
        added.append(e)
        by_id[eid] = e

    # Attestations on a dropped fragment matched its bogus headword ("mo", "ne": common
    # function words in Bible verses), not the word; they are deleted, not moved.
    newly_removed = []
    for e in lexicon:
        if e["entry_id"] in DROP:
            host_id = DROP[e["entry_id"]]
            newly_removed.append(dict(e, removed_reason=DROP_REASON if host_id else ORPHAN_REASON))
    dead = {s["sense_id"] for e in newly_removed for s in e["senses"]}
    kept = [a for a in attestations if a.get("sense_id") not in dead]
    if len(kept) != len(attestations):
        notes.append(f"deleted {len(attestations) - len(kept)} attestations on dropped fragments")
    attestations[:] = kept
    gone = {e["entry_id"] for e in newly_removed}
    lexicon = [e for e in lexicon if e["entry_id"] not in gone] + restored + added

    for e in lexicon:
        if e["entry_id"].startswith("st_JAC_"):
            for s in e["senses"]:
                if s["sense_id"].startswith("st_JAC_"):
                    s["definition_en"] = _strip_lead(s["definition_en"])
    return lexicon, removed, newly_removed, notes, len(restored), len(added)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--attestations", default="data/attestations.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon, removed, attestations = load(args.lexicon), load(args.removed), load(args.attestations)
    before = len(lexicon)
    lexicon, removed, newly_removed, notes, n_restored, n_added = apply(lexicon, removed, attestations)
    print(f"Lexicon {before} -> {len(lexicon)}: restored {n_restored}, added {n_added}, "
          f"dropped {len(newly_removed)}; glosses or headwords fixed in {len(FIX)} entries")
    for n in notes:
        print("  note:", n)
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    for path in (args.lexicon, args.removed, args.attestations):
        shutil.copy2(path, bdir)
    for obj, path in ((lexicon, args.lexicon), (removed + newly_removed, args.removed),
                      (attestations, args.attestations)):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon}, {args.removed} and {args.attestations}.")


if __name__ == "__main__":
    main()
