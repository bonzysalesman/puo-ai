"""Correct Jacottet (1906) noun-list headwords that the first OCR misread.

Candidates came from three checks on every noun-list entry: the headword
against the plural printed beside it (kolot / makoloi), against the column
re-OCR (jacottet_nouns_column_ocr.json), and for OCR debris (t for i, digits,
symbols). Most column-OCR disagreements were that OCR's own misreadings; the
ones below were kept, and each doubtful one was read on the page scan
(Internet Archive "practicalmethodt00jacorich", book pp. 198-210), e.g.
"cupa" is empa, "steo" is sieo, "leffo" is leifo, "bere" is boro.

Where the gloss still carries the misread plural ("malot?, mountain") it is
corrected with the headword. Two noun classes the OCR misread are fixed too
(lekese is class 3, tholoana class 5).

Usage:
  python pipeline/historical/fix_jacottet_misread_headwords.py [--dry-run]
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

SOURCE = "Jacottet 1906, headword re-read from the page scan, p.{}"

# entry_id: (misread headword, headword, gloss or None to keep, noun class or None, book page)
FIX = {
    "st_JAC_e3a8ea57": ("bere", "boro", "liboro, for., gimlet, auger", None, 198),
    "st_JAC_b32fe4b9": ("chu", "-cha", None, None, 199),
    "st_JAC_a7cc2477": ("cupa", "empa", "conj., but", None, 199),
    "st_JAC_164fe789": ("ev", "eo", None, None, 199),
    "st_JAC_7956be96": ("elsve", "etsoe", "conj., as, since (see L. 42, §1)", None, 199),
    "st_JAC_d3c80aea": ("hnmpe", "hampe", None, None, 200),
    "st_JAC_2af4fa4d": ("hakhutšoanvane", "hakhutšoanyane", None, None, 200),
    "st_JAC_fb842b0a": ("hartki", "kariki", "likariki, for., cart, carriage", None, 201),
    "st_JAC_f0c6f1dd": ("hkhutšoanyane", "-khutšoanyane", None, None, 202),
    "st_JAC_56665619": ("kolot", "koloi", "makoloi, waggon", None, 202),
    "st_JAC_e38be888": ("hots", "kotsi", "likotsi, accident", None, 202),
    "st_JAC_4f0cc834": ("lehollo", "lebollo", "mabollo, feast of circumcision", None, 203),
    "st_JAC_69fbaf10": ("lefikta", "lefika", "mafika, rock", None, 203),
    "st_JAC_a396e6eb": ("leffo", "leifo", "maifo, hearth, fire place", None, 203),
    "st_JAC_a303a0ec": ("lethlo", "leihlo", "mahlo, eye", None, 203),
    "st_JAC_2fc5342b": ("lerno", "leino", "meno, tooth", None, 203),
    "st_JAC_e87eafcc": ("lekese", "lekese", "makese, for., case, box", "3", 203),
    "st_JAC_20656b34": ("lemav", "lemao", "mamao, needle", None, 203),
    "st_JAC_f8084624": ("legala", "leqala", "liqala, bamboo", None, 203),
    "st_JAC_c56d66a7": ("lerdle", "lerôle", "marôle and lithôle, dust", None, 203),
    "st_JAC_20a82f1e": ("lesiba", "lesiba", "masiba and litšiba, feather", None, 204),
    "st_JAC_4e7e1885": ("leselt", "leseli", "maseli, light", None, 204),
    "st_JAC_d500117a": ("letsatsé", "letsatsi", "matsatsi, sun, day", None, 204),
    "st_JAC_1b34c215": ("letsokn", "letsoku", "red ochre", None, 204),
    "st_JAC_326619a5": ("lott", "loti", "maloti, mountain", None, 204),
    "st_JAC_a61d7c32": ("maobu", "maoba", "no sing., adv., the day before yesterday", None, 205),
    "st_JAC_ebe46eac": ("moett", "moeti", "baeti, traveller", None, 205),
    "st_JAC_cf4087ed": ("mohatsa", "mohatsa", "husband, wife", None, 205),
    "st_JAC_9e3eeb12": ("mohopu", "mokopu", "mekopu, pumpkin", None, 206),
    "st_JAC_0a627d73": ("monokotgoa", "monokotšoai", "wild raspberry", None, 206),
    "st_JAC_807cfee7": ("moritt", "moriti", "meriti, shadow (of a tree, a hut etc.), shade", "2", 206),
    "st_JAC_47a152cc": ("morutt", "moruti", "baruti, teacher, missionary", None, 207),
    "st_JAC_abfa1f5b": ("most", "mosi", "mesi, smoke", None, 207),
    "st_JAC_55e97403": ("nyoahola", "ngoahola-kola", "adv., the year before last", None, 207),
    "st_JAC_e5ea1863": ("nqgoe", "-ngoe", None, None, 207),
    "st_JAC_aacab3a9": ("ngoc", "-ngoe?", "adj., of what kind? (see L. 26, §2 obs.)", None, 207),
    "st_JAC_cf91c212": ("utate", "ntate moholo", "bo-ntate moholo, my grandfather", "1", 208),
    "st_JAC_89c32b72": ("utle", "ntle", "adv.; ntle ho, prep., see kantle", None, 208),
    "st_JAC_af1ad21f": ("pel", "pel'a", "prep., before", None, 208),
    "st_JAC_4a61d098": ("piempjete", "pjempjete", "lipjempjete, a bird", None, 208),
    "st_JAC_ce56c3e2": ("pontio", "pontšo", "lipontšo, sign", None, 208),
    "st_JAC_17ddc47d": ("santhaa", "santhao", "see kasanthao", None, 209),
    "st_JAC_024996cb": ("seetu", "seeta", "lieta, shoe", None, 209),
    "st_JAC_ca0dd2d0": ("sehlophu", "sehlopha", "lihlopha, troop", None, 209),
    "st_JAC_58ae912b": ("setpone", "seipone", "liipone, window pane, looking glass", None, 209),
    "st_JAC_9ae5c807": ("sepekvre", "sepekere", "lipekere, for., nail", None, 209),
    "st_JAC_96a6d94e": ("steo", "sieo", None, None, 210),
    "st_JAC_539692af": ("tabu", "taba", "litaba, thing, matter, news", None, 210),
    "st_JAC_b6bc4b0b": ("tholoana", "tholoana", "litholoana, fruit", "5", 210),
    "st_JAC_5b40ba41": ("thauto", "thuto", "lithuto, lesson, religion", None, 210),
    "st_JAC_55af0ef7": ("tlas", "tlas'a", "prep., under, below", None, 210),
    "st_JAC_bac9bc97": ("tšvene", "tšoene", "litšoene, baboon", None, 210),
}


def apply(lexicon):
    """Correct headwords in place. Return [(entry_id, old, new)]; [] when already done."""
    by_id = {e["entry_id"]: e for e in lexicon}
    changes = []
    for eid, (_misread, headword, gloss, noun_class, page) in FIX.items():
        e = by_id.get(eid)
        if e is None:
            continue
        old = e["headword_sesotho"][0]["orthographic"]
        s = next(s for s in e["senses"] if s["sense_id"].startswith(eid))
        before = (old, s["definition_en"], e["morphology"].get("noun_class"))
        if old != headword:
            _set_headword(e, headword)
            e["morphology"]["root"] = headword
        if gloss and s["definition_en"] != gloss:
            s["definition_en"] = gloss
        if noun_class:
            e["morphology"]["noun_class"] = noun_class
        after = (headword, s["definition_en"], e["morphology"].get("noun_class"))
        if after != before:
            s["gloss_source"] = SOURCE.format(page)
            changes.append((eid, before, after))
    return changes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    lexicon = json.load(open(args.lexicon, encoding="utf-8"))
    changes = apply(lexicon)
    print(f"Corrected {len(changes)} Jacottet entries:")
    for eid, (oh, og, oc), (nh, ng, nc) in changes:
        print(f"  {oh:16} -> {nh:16} | {ng[:45]}" + (f"  (class {oc} -> {nc})" if oc != nc else ""))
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
