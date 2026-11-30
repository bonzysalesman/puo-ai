"""Split homographs that inject merged on Sesotho spelling alone.

Before inject stopped doing so, a staged entry with no English headword was
merged into the first lexicon entry with the same Sesotho spelling. For hoba
that put four Mabille verbs (to smear; to be refused; to hum; to beat with a
stone), which Mabille lists as four separate entries, into the Jacottet entry
for the conjunction hoba "that".

For each entry in SPLITS this moves every sense that came from another entry
(its sense_id starts with that entry's id) back into an entry rebuilt from the
staged file, keeps the sense objects and their IDs (so attestations still
resolve), and resets the host entry's POS and noun class.

Usage:
  python pipeline/export/split_homographs.py [--dry-run]
  python pipeline/export/split_homographs.py --report reports/spelling_only_merges.json
"""
import argparse
import copy
import datetime
import glob
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pos import canonicalize_pos  # noqa: E402

STAGED_GLOB = "historical/staged/*.json"
# Reviewed against reports/spelling_only_merges.json. Mabille prints its
# homographs as separate entries, so merged Mabille entries are split unless
# the merged sense is a duplicate; across dictionaries only different words
# are split.
#
# host entry_id: dict(split=[source entry ids] (default: all merged-in
# sources), pos= host POS (default: the host's staged POS), noun_class=,
# reason=)
SPLITS = {
    "st_JAC_4273fe63": dict(pos="conj.", noun_class="unknown",
                            reason="hoba conj. 'that' (Jacottet) vs four Mabille verbs hoba"),
    'st_JAC_e3a8ea57': dict(pos='n.', reason="bere 'for., gimlet, auger' vs 'Bear.'"),
    'st_JAC_ce98c3e1': dict(pos='conj.', reason="eba ', eabu, ebile ekaba, etlaba,' vs 'to swing, to rock; to become dizzy; ebis'"),
    'st_JAC_28df8c88': dict(split=['st_MAB_B11_bf7cb8fe', 'st_MAB_B11_c51cfff6', 'st_MAB_B11_dc6c9f13', 'st_MAB_B11_5dd91b7b', 'st_MAB_B11_5113f925', 'st_MAB_B11_3d1e715f'], pos='conj.', reason="ha ', couj., when, if, as (see L.' vs 'at (with a proper name or a pronoun); ha'; 'no; ha ke tsebe, I do not know.'; 'form of th; kept: Mabille ha 'when, if' is the same conjunction"),
    'st_JAC_2a993412': dict(split=['st_MAB_B11_3ebc6133'], pos=['adv.', 'n.'], reason="hae ', adv , at home' vs '3rd. pers. sing., 1st. class, his, her; '; kept: Mabille hae 'home, at home' is the same word"),
    'st_PAR_b8eac2f0': dict(split=['st_MAB_B9_b39cc902'], reason="etsa 'to make, to do' vs 'to disperse, to become scattered.'; kept: Mabille etsa 'to do, to make' is the same verb"),
    'st_PAR_c65130e6': dict(split=['st_MAB_B10_8f79f497'], reason="fola 'to recover, to get well' vs 'to hide oneself by stooping down.'; kept: Mabille fola 'to recover' is the same verb"),
    'st_PAR_88f3ba53': dict(split=['st_MAB_B10_8b42f14c'], reason="fula 'to graze' vs 'to shoot (with the bow), to dart.'; kept: Mabille fula 'to graze' is the same verb"),
    'st_MAB_B7_84e6a96f': dict(reason="Chaha 'to reap much.' vs 'to beat.'"),
    'st_MAB_B7_c2e0def5': dict(reason="Chaka 'war axe.' vs 'to take a walk, to walk about; chakisa, '"),
    'st_MAB_B7_9671708a': dict(reason="Chakatsa 'to flower (of maize only).' vs 'male flower of maize.'"),
    'st_MAB_B8_874ded5d': dict(reason="Chebeke 'the bush Erica.' vs '(d.) gable.'"),
    'st_MAB_B8_dd2ae9f3': dict(reason="Chela 'to go away, to walk to and fro' vs 'from ho reka; to be in difficulties, in '"),
    'st_MAB_B8_ac1eaa66': dict(reason="Chōpha 'to annoy too much, to bewitch.' vs 'to choose.'"),
    'st_MAB_B8_7f8ef69a': dict(reason="Eare '(f.) farthing (in the Bible).' vs '(e.) dinner.'"),
    'st_MAB_B8_395e613f': dict(reason="Ee 'indeed!' vs 'dem. pron. of the 5th class sing. and of'"),
    'st_MAB_B9_389ea2b9': dict(reason="Ela 'dem. pron. of the 5th class si' vs 'to become clear; elisa, v. t., to dilute'"),
    'st_MAB_B9_cbcabfd5': dict(reason="Eo 'dem. pron. of the 5th class si' vs 'there; eo eo eo, there!'"),
    'st_MAB_B9_9276cc4c': dict(reason="E(e)pa 'to dig; ephla, v. t., to dig f' vs 'to call together a public gathering; sep'"),
    'st_MAB_B9_512d1995': dict(reason="Fafatsa 'to sprinkle; v. n., to rain sl' vs 'to lance the head of a child.'"),
    'st_MAB_B9_37b041d2': dict(reason="Fahla 'to hurt, to sprain; to hurt mo' vs 'to dazzle, to displease, to offend, to s'; 'to crush grain on a mill.'; 'ho re fahla, to "),
    'st_MAB_DEMO_fc08d96e': dict(reason="Bōea 'to return, to come back; ho bō' vs 'wool, hair of the body; boea bo liqala, '"),
    'st_MAB_DEMO_5f2c6b08': dict(reason="Bohla 'to diminish, to decrease, to g' vs 'to belch, to low; uèna u nong u bohloe k'"),
    'st_MAB_DEMO_a376d412': dict(reason="Bōhla 'to be acrid in the mouth.' vs 'sourness.'"),
    'st_MAB_DEMO_e3acf2c2': dict(reason="Bohlahlo 'the plant Dimorphotheca Tragus' vs 'act of giving back marriage cattle in or'"),
    'st_MAB_DEMO_0689fb5d': dict(reason="Bohlasa 'sourness.' vs 'assegai; ho hlaba mothō bohlasa, to stab'"),
    'st_MAB_B10_9cd7d8f6': dict(reason="Fōfa 'to become weak, thin; kofi e f' vs 'to fly; fōfēla, v. t., to fly to; fōfēla'"),
    'st_MAB_B10_0e352642': dict(reason="Fōka 'to blow (of the wind); fōkisa,' vs 'to sprinkle.'"),
    'st_MAB_B10_07003ab1': dict(reason="Fōma 'to assent, to know.' vs 'consent; pōli ea fōma, goat slaughtered '"),
    'st_MAB_B10_2a1451e7': dict(reason="Fōra 'France.' vs 'to graze well, to become satisfied.'"),
    'st_MAB_B10_eee6972f': dict(reason="Foraha '(d.), to load, wagonload.' vs '(d.), to load up.'"),
    'st_MAB_B10_057e12f3': dict(reason="Fufumetsa 'to pack in a narrow vessel; to' vs 'to scold, to get angry with.'"),
    'st_MAB_B10_9bac3a93': dict(reason="Fukuthoane 'the plant Manulea Crassifolia,' vs 'the plant Hieracium capense, L.'"),
    'st_MAB_B10_47b3991a': dict(reason="Funya-funya 'softness; kōbo e funya-funya, ' vs 'ho re funya-funya, to work in a hurry, t'"),
    'st_MAB_B10_e2d65614': dict(reason="Futama 'to sit down.' vs 'a species of grass; snake.'"),
    'st_MAB_B10_57a5cdeb': dict(reason="Fuu 'to blow bellows, to blacksmith' vs 'ho re fuu, to be quite drunk.'"),
    'st_MAB_B11_79bc9e47': dict(reason="hoa 'form of the same pronoun in th' vs 'n., to shout, to call; Ad na, to shout t'"),
    'st_MAB_B11_b22d957b': dict(reason="Haba 'to strive for, to work for; ha' vs 'ho haba mpa, to draw the stomach in; hab'"),
    'st_MAB_B11_7b2372e1': dict(reason="Hafa '(d.), hut tax; duty; tax.' vs '(d.), to pay a tax; hafisa, v. t., to im'; 'to scatter, to disperse, to be prodigal,'"),
    'st_MAB_B12_afb742cd': dict(reason="Heha 't., only in this sentence ha k' vs 't., to answer in suc! a way that the per'"),
    'st_MAB_B12_ccb0573b': dict(reason="Hoballa 'n., to be heard well, far, to ' vs 'n., to walk abreast; to walk being seen '"),
    'st_MAB_B12_e44cd597': dict(reason="Hobéla 'n., to dance; Adbélla, v. t., ' vs 't., todo much of a thing (as: to cook mu'"),
}
# host entry_id: why its merged-in senses are the same word and stay.
KEEP = {
    'st_JAC_959ab8ab': 'bobeli: same word: second / pair',
    'st_JAC_a6351a94': 'ere: same word: when',
    'st_JAC_5ebcc522': 'habeli: same word: twice',
    'st_JAC_06055415': 'habo: same word: at home of',
    'st_JAC_d626196a': 'habonolo: same word: softly',
    'st_JAC_5c2de0fe': 'hararo: same word: thrice',
    'st_JAC_1ad2e410': 'hare: same word: in the middle',
    'st_JAC_e3fe1f89': 'hathata: same word: roughly, hard',
    'st_PAR_44f7a2a8': 'batla: same verb',
    'st_PAR_3fb2c5a3': 'besa: same verb',
    'st_PAR_437268ff': 'Bibele: same word',
    'st_PAR_00438c26': 'bina: same verb',
    'st_PAR_3565338c': 'bitsa: same verb',
    'st_PAR_f2cfe532': 'bofa: same verb',
    'st_PAR_ee1b349b': 'etselletsa: same verb (Mabille printed it twice)',
    'st_PAR_dff470d6': 'fosa: same verb',
    'st_PAR_31b3b315': 'futhumala: same verb',
    'st_PAR_f528a1bd': 'haha: same verb',
    'st_PAR_2463f289': 'hata: same verb: to tread / to take a step',
    'st_MAB_B9_d3ef8d93': 'Etsoare ha: duplicate OCR of the same entry',
    'st_MAB_B9_ec464ac7': 'Etsoe: duplicate OCR of the same entry',
    'st_MAB_B12_ac9d8496': 'Ho: same particle; garbled OCR of one entry',
}
# Mabille marks verbs "t." (transitive) or "n." (neuter, i.e. intransitive).
_MABILLE_VERB = {"t": "v. t.", "n": "v.n."}


def source_entry_id(sense_id):
    """st_MAB_B12_cd53154d_s1 -> st_MAB_B12_cd53154d (Jacottet/Mabille/Paroz style)."""
    return re.sub(r"_s\d+(_\d+)?$", "", sense_id)


def is_own(entry, sense):
    # Own senses are "<entry_id>.<local>" or "<entry_id>_s<N>".
    sid, eid = sense["sense_id"], entry["entry_id"]
    return sid.startswith(eid + ".") or source_entry_id(sid) == eid


def foreign_senses(entry):
    return [s for s in entry.get("senses", []) if not is_own(entry, s)]


def load_staged(pattern=STAGED_GLOB):
    by_id = {}
    for path in sorted(glob.glob(pattern)):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for e in data if isinstance(data, list) else []:
            if isinstance(e, dict) and e.get("entry_id"):
                by_id.setdefault(e["entry_id"], e)
    return by_id


def _pos_for(staged, senses):
    m = re.match(r"\s*([tn])\.,", senses[0].get("definition_en", ""))
    if m and staged["entry_id"].startswith("st_MAB_"):
        return canonicalize_pos(_MABILLE_VERB[m.group(1)])
    return canonicalize_pos(staged.get("pos", []))


def split_entry(lexicon, host_id, spec, staged):
    """Return (lexicon, new_entry_ids). Raises if a source entry can't be rebuilt."""
    ids = {e["entry_id"] for e in lexicon}
    i = next(k for k, e in enumerate(lexicon) if e["entry_id"] == host_id)
    host = lexicon[i]
    groups = {}
    for s in foreign_senses(host):
        groups.setdefault(source_entry_id(s["sense_id"]), []).append(s)
    if spec.get("split") is not None:
        unknown = set(spec["split"]) - set(groups)
        if unknown:
            raise ValueError(f"{host_id}: {sorted(unknown)} are not merged into it")
        groups = {k: v for k, v in groups.items() if k in spec["split"]}
    new = []
    for src_id, senses in groups.items():
        if src_id in ids:
            raise ValueError(f"{src_id} already exists; it was not merged into {host_id}")
        if src_id not in staged:
            raise ValueError(f"{src_id}: no staged entry to rebuild it from")
        e = copy.deepcopy(staged[src_id])
        e["senses"] = senses
        e["pos"] = _pos_for(e, senses)
        e["split_from"] = host_id
        new.append(e)
    moved = {id(s) for v in groups.values() for s in v}
    host["senses"] = [s for s in host["senses"] if id(s) not in moved]
    if spec.get("pos") is not None:
        host["pos"] = canonicalize_pos(spec["pos"])
    elif host_id in staged:
        kept = {source_entry_id(s["sense_id"]) for s in foreign_senses(host)}
        host["pos"] = canonicalize_pos(list(staged[host_id].get("pos", []))
                                       + [p for k in kept if k in staged for p in staged[k].get("pos", [])])
    if spec.get("noun_class"):
        host.setdefault("morphology", {})["noun_class"] = spec["noun_class"]
    return lexicon[: i + 1] + new + lexicon[i + 1:], [e["entry_id"] for e in new]


def pending_sources(entry, spec):
    merged = {source_entry_id(s["sense_id"]) for s in foreign_senses(entry)}
    return merged if spec.get("split") is None else merged & set(spec["split"])


def spelling_only_merges(lexicon):
    """Entries without an English headword that hold senses from other entries
    and have not been reviewed (in SPLITS or KEEP)."""
    out = []
    for e in lexicon:
        foreign = foreign_senses(e)
        reviewed = e["entry_id"] in KEEP or (e["entry_id"] in SPLITS and not pending_sources(e, SPLITS[e["entry_id"]]))
        if foreign and not reviewed and not str(e.get("headword_english", "")).strip():
            out.append({"entry_id": e["entry_id"], "headword": e["headword_sesotho"][0]["orthographic"],
                        "own": [s["definition_en"] for s in e["senses"] if s not in foreign],
                        "merged_in": [{"from": source_entry_id(s["sense_id"]), "definition": s["definition_en"]}
                                      for s in foreign]})
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--staged", default=STAGED_GLOB)
    p.add_argument("--report", help="write the remaining spelling-only merges here and exit")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    with open(args.lexicon, encoding="utf-8") as f:
        lexicon = json.load(f)
    if args.report:
        rows = spelling_only_merges(lexicon)
        os.makedirs(os.path.dirname(args.report) or ".", exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2, ensure_ascii=False)
        print(f"{len(rows)} entries hold senses merged on spelling alone -> {args.report}")
        return
    staged = load_staged(args.staged)
    for host_id, spec in SPLITS.items():
        host = next((e for e in lexicon if e["entry_id"] == host_id), None)
        if host is None or not pending_sources(host, spec):
            continue
        lexicon, new_ids = split_entry(lexicon, host_id, spec, staged)
        print(f"{host['headword_sesotho'][0]['orthographic']}: split off {len(new_ids)}")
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
