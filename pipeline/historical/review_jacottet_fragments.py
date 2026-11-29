"""Apply hand-reviewed Jacottet (1906) fragment joins.

repair_jacottet_fragments.py left 96 groups for review because the column OCR
did not confirm them. Each was checked against the scan text
(historical/jacottet/jacottet_nouns_column_ocr.json) and the raw lines. In most
accepted groups only the first one or two continuation lines belong to the
entry; the rest is the next entry, which the re-segmentation swallowed.

DECISIONS maps entry_id to (k, gloss): append the first k continuation lines
and remove their fragment entries; gloss, if given, replaces the joined text
(OCR typos corrected where the scan shows the word). Groups not listed stay as
they are: either the scan shows no continuation, or the headword/gloss is too
garbled to fix with confidence.

Usage:
  python pipeline/historical/review_jacottet_fragments.py [--dry-run]
"""
import argparse
import collections
import datetime
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repair_jacottet_fragments as rjf  # noqa: E402

DECISIONS = {
    'st_JAC_6cf62d8b': (1, None),  # bobebe + ['light'] | scan p.198: bobebe (6). lightness; ad]. heht
    'st_JAC_e3a8ea57': (1, None),  # bere + ['auger'] | auto scan match missed; checked by hand
    'st_JAC_e7a0aeba': (1, 'meno e le ‘melt (6), eighth'),  # boroba + ['eigth'] | scan p.198: boroba meno e le Vineli (6). eleth
    'st_JAC_6640b67e': (1, '(fem., —chitjana) adj.; round, hornless (ox)'),  # chitja + ['adj.; round, — hornless'] | scan p.199: —chitja, (fem, —chéitjana ) adj; round,  horuless (ox)
    'st_JAC_c2762ad6': (1, None),  # emere + ['cket'] | auto scan match missed; checked by hand
    'st_JAC_164fe789': (2, 'adv. (with negative verb to be) not there (see L. 25, §4)'),  # ev + ['to be) not there (see', 'L. 25, §4)'] | auto scan match missed; checked by hand
    'st_JAC_72a2fac4': (1, None),  # fartki + ['pork'] | auto scan match missed; checked by hand
    'st_JAC_4c8fa43d': (1, 'meno ele ’melt, adv., eight times'),  # haboroba + ['cight times'] | scan p.199: habaraba meno ele meld, ady., eight times
    'st_JAC_8a14e3ec': (1, None),  # hakalo + ['much'] | scan p.200: hakalo, ady., so much. as much
    'st_JAC_42598a52': (3, 'adv., at my parents’ house'),  # heso + ['the', 'parents ’', 'house'] | scan p.200: heso, ady., at my parents’ house
    'st_JAC_e06a97d2': (1, 'conj., that (expressing a fact, see L. 41, §3)'),  # hore + ['a see L. 41, §3)'] | scan p.200: hore, conj., that (expressing a fact, see Li. 41, $3)
    'st_JAC_b84b1a8c': (2, 'adv., in the morning'),  # hosasane + ['inorning ® .', 'in the'] | auto scan match missed; checked by hand
    'st_JAC_b7dd93d5': (2, 'prep., by, with, in, according to (see L. 21, §7; L. 22, §4)'),  # ka + ['ding to (see I. 21, §7;', 'L. 22, §+)'] | scan p.201: ka, prep.. by, with, in, aceor- ding to (see Fi 21. $7: L.
    'st_JAC_67f72dd1': (2, '? adj., how many ? with negat. verb to be: few (see L. 17, §3)'),  # kae + ['with negat. verb to be:', 'few (see L, 17 §3)'] | auto scan match missed; checked by hand
    'st_JAC_ad0efe2c': (1, None),  # kahlolo + ['ment'] | auto scan match missed; checked by hand
    'st_JAC_5cf5622f': (1, None),  # kalakune + ['turkey'] | auto scan match missed; checked by hand
    'st_JAC_fb842b0a': (1, None),  # hartki + ['carriage'] | auto scan match missed; checked by hand
    'st_JAC_f3c2ba25': (1, None),  # katlase + ['below'] | scan p.201: katlase, adv. underneath, below
    'st_JAC_d9623760': (1, None),  # kharafu + ['spade'] | auto scan match missed; checked by hand
    'st_JAC_f0c6f1dd': (1, None),  # hkhutšoanyane + ['little'] | scan p.202: —hkhutsSoanyane, adj., short, httle
    'st_JAC_1b5ede68': (1, 'adv., there yonder; (ka) koana ho, prep., on the farther side of'),  # koana + ['the farther side of'] | scan p.202: koana, adv., there yonder; (ka) koana ho, prep.. on the fa
    'st_JAC_4d67569c': (1, None),  # lekhotla + ['tribunal'] | auto scan match missed; checked by hand
    'st_JAC_453ff27f': (2, 'manaka and linaka, horn'),  # lenaka + ['mamaty,', 'ka, horn'] | scan p.203: lenaka (3) mauaka and liua- ka, horn
    'st_JAC_e7f49c81': (1, None),  # lerole + ['calf'] | auto scan match missed; checked by hand
    'st_JAC_c56d66a7': (1, None),  # lerdle + ['dust'] | scan p.203: lerûle (3) marôle and Irthsle, dust
    'st_JAC_c1552042': (2, 'marumo, assegai, spear'),  # lernmo + ['assegai', 'spear,'] | auto scan match missed; checked by hand
    'st_JAC_177e4da2': (1, 'drunkard'),  # letahoa + ['kard'] | auto scan match missed; checked by hand
    'st_JAC_937e7973': (1, None),  # lerenkele + ['shop, store'] | auto scan match missed; checked by hand
    'st_JAC_f8110dbf': (1, None),  # malome + ['ternal uncle'] | scan p.204: malome (1) bo-malome, ma- ternal uncle
    'st_JAC_28f5680d': (1, None),  # maobeng + ['some time ago'] | auto scan match missed; checked by hand
    'st_JAC_ba8a80b2': (1, None),  # matla + ['adj. strong'] | scan p.204: mala (3), no sing., bowels
    'st_JAC_7883ac5c': (2, 'pl. of moso, early morning; ka meso, adv., in the early morning'),  # meso + ['morning; ka meso, adv.,', 'in the early morning'] | scan p.205: meso (2), pl. of moso, early morning ; ka meso, adv., in t
    'st_JAC_b716ec9c': (1, None),  # mochana + ['phew, niece'] | auto scan match missed; checked by hand
    'st_JAC_8b0d373f': (1, None),  # mohoma + ['plough'] | auto scan match missed; checked by hand
    'st_JAC_a21f3879': (1, 'servant'),  # mohlanka + ['vant.'] | auto scan match missed; checked by hand
    'st_JAC_f3652877': (1, None),  # mokhoro + ['house, kitchen'] | auto scan match missed; checked by hand
    'st_JAC_319ceb0d': (1, None),  # molisana + ['boy'] | scan p.206: molisana (1) balrsuna, herd hoy
    'st_JAC_23f4b167': (1, 'redeemer'),  # molopolli + ['mer'] | auto scan match missed; checked by hand
    'st_JAC_94ae003c': (1, None),  # molumo + ['sound'] | auto scan match missed; checked by hand
    'st_JAC_59d09d70': (1, 'willow tree'),  # moluoane + ['low tree'] | auto scan match missed; checked by hand
    'st_JAC_0a627d73': (1, None),  # monokotgoa + ['berry'] | auto scan match missed; checked by hand
    'st_JAC_5b422159': (1, 'doorway'),  # monyako + ['way'] | scan p.206: monyako (2) menyako, door willy
    'st_JAC_2b2f1bc8': (1, 'reward, payment'),  # moputso + ['payment,'] | auto scan match missed; checked by hand
    'st_JAC_807cfee7': (1, '(2) meriti, shadow (of a tree, a hut etc.), shade'),  # moritt + ['shade'] | scan p.206: moriti, (2) meriti, shadow (of a tree, a hut ete,). shade
    'st_JAC_47a152cc': (1, None),  # morutt + ['missionary'] | auto scan match missed; checked by hand
    'st_JAC_55e97403': (1, None),  # nyoahola + ['before last'] | scan p.207: ngoahola, adv., last year
    'st_JAC_20a72861': (1, 'adv., after sunset'),  # phirimana + ['sun set'] | auto scan match missed; checked by hand
    'st_JAC_4a61d098': (1, None),  # piempjete + ['bird'] | auto scan match missed; checked by hand
    'st_JAC_a5720276': (1, None),  # putsoa + ['na), adj., grey'] | scan p.208: —putsoa, (fem., — prilutsoa-
    'st_JAC_8ce3155d': (1, None),  # ra + ['a young man'] | auto scan match missed; checked by hand
    'st_JAC_79c7b287': (1, None),  # seaparo + ['clothes'] | auto scan match missed; checked by hand
    'st_JAC_ce409ae5': (1, None),  # sechaba + ['nation'] | auto scan match missed; checked by hand
    'st_JAC_30a3fd17': (1, None),  # sefenstere + ['window'] | auto scan match missed; checked by hand
    'st_JAC_6a8f738f': (1, None),  # sekhurufu + ['screw'] | auto scan match missed; checked by hand
    'st_JAC_2eefd84b': (1, 'dung used as fuel'),  # ses + ['fuel'] | auto scan match missed; checked by hand
    'st_JAC_6706380e': (1, None),  # soeu + ['white'] | scan p.210: —sveu, (fem., — suoan«a), ad]. white
    'st_JAC_f9a6af2c': (1, None),  # teronko + ['prison'] | auto scan match missed; checked by hand
    'st_JAC_5b40ba41': (1, None),  # thauto + ['ligion'] | auto scan match missed; checked by hand
    'st_JAC_3d4a5f83': (1, None),  # ts + ['black'] | auto scan match missed; checked by hand
    'st_JAC_bc5e98f9': (1, None),  # tšukulu + ['ceros'] | auto scan match missed; checked by hand
}


def apply_decisions(lexicon, attestations, raw, decisions=DECISIONS):
    attested = {a.get("sense_id") for a in attestations}
    idx = collections.defaultdict(list)
    for e in lexicon:
        if e["entry_id"].startswith(rjf.PREFIX) and e.get("senses"):
            idx[(e["headword_sesotho"][0]["orthographic"],
                 e["senses"][0].get("definition_en", "").strip())].append(e)

    def find(rec):
        hits = idx.get((rjf.clean_sesotho(rec.get("headword") or ""), (rec.get("english") or "").strip()))
        return hits[0] if hits and len(hits) == 1 else None

    fixed, gone, notes = [], set(), []
    for anchor, conts, _ in rjf.resegment(raw):
        a = find(anchor)
        if a is None or a["entry_id"] not in decisions:
            continue
        k, override = decisions[a["entry_id"]]
        take = conts[:k]
        s = a["senses"][0]
        gloss = s.get("definition_en", "").strip()
        for c in take:
            gloss = rjf.join(gloss, rjf.line_of(c))
        s["definition_en"] = override or rjf.tidy(gloss)
        s["gloss_source"] = ("Jacottet 1906, reviewed against column OCR; continuation lines "
                             "re-attached: " + " | ".join(rjf.line_of(c) for c in take))
        fixed.append(a["entry_id"])
        for c in take:
            f = find(c)
            if f is None:
                notes.append(f"{a['entry_id']}: fragment {rjf.line_of(c)!r} not in lexicon")
            elif any(x["sense_id"] in attested for x in f["senses"]):
                notes.append(f"{a['entry_id']}: fragment {rjf.line_of(c)!r} is attested, kept")
            else:
                gone.add(f["entry_id"])
    missing = sorted(set(decisions) - set(fixed))
    kept = [e for e in lexicon if e["entry_id"] not in gone]
    removed = [dict(e, removed_reason="jacottet_gloss_fragment") for e in lexicon if e["entry_id"] in gone]
    return kept, removed, fixed, missing, notes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--attestations", default="data/attestations.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--raw", default=rjf.RAW)
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon = load(args.lexicon)
    before = {e["entry_id"]: e["senses"][0].get("definition_en", "") for e in lexicon if e.get("senses")}
    kept, removed, fixed, missing, notes = apply_decisions(lexicon, load(args.attestations), load(args.raw))
    print(f"Glosses fixed: {len(fixed)}; fragment entries removed: {len(removed)}")
    for n in notes + [f"{m}: not found" for m in missing]:
        print("  note:", n)
    if args.dry_run:
        for e in kept:
            if e["entry_id"] in fixed:
                print(f"  {e['headword_sesotho'][0]['orthographic'][:14]:14} {before[e['entry_id']]!r} -> "
                      f"{e['senses'][0]['definition_en']!r}")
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
