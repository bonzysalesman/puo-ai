"""Re-read the Casalis G-O pages on the page images, held entries included.

The G-O batches were staged from the Internet Archive OCR of
sources/pdfs/englishsothovoca00casauoft.pdf. The entries that reached the
lexicon are garbled too ("kamore o khololiali" for "kamore e khōlōhali",
"(to stop ) ho enia," for "(to stop) ho èma, ho re futla; ..."), and a wrapped
line often swallowed the next entry (Hack inside Habituate, Hair inside
Hailstone). casalis_go_held.py lists the 192 entries that never got in.

historical/casalis/casalis_go_read.tsv holds every entry printed on the pages
read so far, one row each:

    entry_id  PDF page  English headword  POS as printed  Sesotho headword  gloss

A POS the book omits is given as "=tag" (Heretic, "=noun"); a misprinted
label as the one meant (Hemlock, "a." -> "n."). "n. and v." (Issue, Itch)
gives a noun and a verb item.

The gloss is the whole Sesotho side as printed, its English sub-headwords in
plain text; words broken at a line end are joined, misprints are kept
("hlōlōheloa,"), and so are the 1915 letters (š, ō, è). The Sesotho headword
is the first equivalent, without an English gloss in brackets.

Row IDs:
  - an entry of the lexicon -> that entry is corrected (it must have one sense);
  - a held G-O entry (casalis_go_held.json) -> it is added under its staged ID;
  - st_CAS_P<page>_<hash> -> an entry the OCR lost, added;
  - <staged ID>_s1 -> a Casalis entry merged as a sense of another entry
    (Harp, n. inside the general Harp): only that sense is corrected.
A new entry is accepted only when its ID belongs to the row's page: a held
entry staged from that page, or st_CAS_P<page>_<hash> with the matching page.
The already-committed letter M rows (pp. 145-148) predate this rule and use
opaque st_CAS_M_* IDs; they are allowed only on those pages.
Held entries that repeat an entry are listed in DUPLICATES; injected entries
that repeat one in LEX_DUPLICATES, and are recorded as removed.

Usage:
  python pipeline/historical/fix_casalis_go_pages.py [--dry-run]
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fix_paroz_pos import _item  # noqa: E402

DATA = "historical/casalis/casalis_go_read.tsv"
HELD = "historical/casalis/casalis_go_held.json"
SOURCE = "Casalis, read from the page image, PDF p.{}"
DERIVATION = "Historical Entry (Casalis, re-read)"
_PAGE_ID = re.compile(r"st_CAS_P(\d+)_[0-9a-f]{8}")
LEGACY_M_PAGES = range(145, 149)
# Pre-guard read rows whose ID does not encode their page: Lion is printed on
# p. 139 with a P140 id (the surrounding entries and the page order confirm).
LEGACY_ID_PAGE_MISMATCH = {"st_CAS_P140_34bc203e"}

_POS = {
    "n.": ("noun", []),
    "v.": ("verb", []),
    "v. n.": ("verb", ["intransitive"]),
    "adj.": ("adjective", []),
    "adv.": ("adverb", []),
    "prep.": ("preposition", []),
    "conj.": ("conjunction", []),
    "interj.": ("interjection", []),
    "int": ("interjection", []),
    "pron.": ("pronoun", []),
    "pron. poss.": ("pronoun", ["possessive"]),
    "pron. pers. sing.": ("pronoun", []),  # the lexicon keeps no person or number
}

# held entry: the entry it repeats. The I batch was staged from two
# overlapping OCR passes, so some held entries are second copies of an entry
# already in the lexicon; they go into its merged_from instead of being added.
DUPLICATES = {
    "st_CAS_I_2bf6f89a": "st_CAS_I_b8e0ddb3",  # "Ihisy, mokhotlo" = Ibis
    "st_CAS_I_53e32691": "st_CAS_I_fbafc065",  # Illbred
    "st_CAS_I_d475a35c": "st_CAS_I_64ee6b07",  # Immunity
    "st_CAS_I_9a590e0e": "st_CAS_I_95234642",  # Impassable
    "st_CAS_I_3bb6bc1d": "st_CAS_I_d861b171",  # Impotency
    "st_CAS_I_43f140c2": "st_CAS_I_59b1e4d6",  # Inanition
    "st_CAS_I_b2eec219": "st_CAS_I_8e035db4",  # Incertitude
    "st_CAS_I_7b055948": "st_CAS_I_a4491163",  # Inch
    "st_CAS_I_d8cd8e90": "st_CAS_I_8cbd8054",  # Inconvenient
    "st_CAS_I_99940ab4": "st_CAS_I_65032756",  # Indebted
    "st_CAS_I_677d2e3d": "st_CAS_I_759022c9",  # Indigestion
    "st_CAS_I_d63c84e8": "st_CAS_I_493c4f34",  # Indispensable
    "st_CAS_I_7e878935": "st_CAS_I_c9e22526",  # Indissoluble
    "st_CAS_I_d2fb40b2": "st_CAS_I_a989c868",  # Inexpensive
    "st_CAS_I_ada71bbf": "st_CAS_I_c8b659ff",  # Infection
    "st_CAS_I_9658a2cb": "st_CAS_I_e723a2b1",  # Instruction
    "st_CAS_I_77664ed6": "st_CAS_I_31bf3289",  # Insubordination
    "st_CAS_I_5b02c387": "st_CAS_I_8c1a04a7",  # Interpellation
    "st_CAS_I_f9a7a06f": "st_CAS_I_0c8b380d",  # Intolerance
    "st_CAS_I_08fecce3": "st_CAS_I_f5679601",  # Irritation
    "st_CAS_J_702b1da7": "st_CAS_J_ba7108b6",  # Jewel
    "st_CAS_J_dd14d500": "st_CAS_J_a440b49b",  # June
    "st_CAS_K_d5a3048d": "st_CAS_K_dfe3e3ba",  # Know
    "st_CAS_K_aa36ead6": "st_CAS_K_542eb37e",  # Knowing
    "st_CAS_L_7b63d1ae": "st_CAS_L_fc08ec73",  # Lachrymose
    "st_CAS_L_c6dccb42": "st_CAS_L_40a61eec",  # Landlord
    "st_CAS_L_7de3c3e1": "st_CAS_L_6a91be4a",  # Latin
    "st_CAS_L_72a2e995": "st_CAS_L_d45fc9a2",  # Laughter
    "st_CAS_L_13229194": "st_CAS_L_b0922c0a",  # League
    "st_CAS_L_0d2be67e": "st_CAS_L_1c6d9d6a",  # Least
    "st_CAS_L_191261af": "st_CAS_L_8d01ecec",  # Left-handed
    "st_CAS_L_a6cab107": "st_CAS_L_6386cfab",  # Lenient
    "st_CAS_L_957ce04f": "st_CAS_L_576df922",  # Lens
    "st_CAS_L_47cd09fc": "st_CAS_L_4b493354",  # Lessen
}
# injected entry: the entry it repeats. Both copies reached the lexicon; the
# second is folded into the first's merged_from and recorded as removed.
LEX_DUPLICATES = {
    "st_CAS_I_91ce86c3": "st_CAS_I_8f4925f3",  # Inaccuracy
    "st_CAS_I_8106b348": "st_CAS_I_2768142c",  # Incriminate
    "st_CAS_I_4bd2e164": "st_CAS_I_cebcfaf1",  # Indolence
    "st_CAS_I_52e75fbf": "st_CAS_I_26d53b61",  # "In, n." = Inn
    "st_CAS_I_7182b080": "st_CAS_I_9e14bd44",  # Intoxicate
    "st_CAS_K_d0b338a8": "st_CAS_K_ef8368fc",  # Keeper
    "st_CAS_K_2c260823": "st_CAS_K_9935a93a",  # "Ki" = Kin
    "st_CAS_L_7ce12438": "st_CAS_L_a7d76880",  # "Lucky, ho hloka" = Lack
    "st_CAS_L_d2516153": "st_CAS_L_4fffe46f",  # "Lade" = Laden
    "st_CAS_L_c8721f0b": "st_CAS_L_0547163f",  # "Lad'it" = Laxity
    "st_CAS_L_71b8c3d6": "st_CAS_L_857e4ce1",  # "Label" = Libel
    "st_CAS_L_39fbd34e": "st_CAS_L_c40edecc",  # Luminary (held 'Luminarij', injected as re-read duplicate)
    # Letter M was staged from the old OCR and then re-read on the page
    # images; the OCR copies overlap the re-read entries and are dropped.
    "st_CAS_M_5133041a": "st_CAS_M_8699d82a",  # Machine
    "st_CAS_M_36f6f772": "st_CAS_M_7bde51a4",  # Madman
    "st_CAS_M_8eff3229": "st_CAS_M_c8f7e3f4",  # Magic
    "st_CAS_M_650cbe26": "st_CAS_M_14bac7d2",  # Magistracy
    "st_CAS_M_4fdaa72a": "st_CAS_M_3a24d7c2",  # Maid
    "st_CAS_M_400b47a6": "st_CAS_M_11f26e73",  # Maiden
    "st_CAS_M_bb0decd5": "st_CAS_M_7f27e1c0",  # Mail
    "st_CAS_M_146a67cf": "st_CAS_M_c06e872c",  # Maize
    "st_CAS_M_598b5fbf": "st_CAS_M_be6804fa",  # Make
    "st_CAS_M_c744d1be": "st_CAS_M_32def859",  # Maker
    "st_CAS_M_3a8b711f": "st_CAS_M_e4b01868",  # Malediction
    "st_CAS_M_e10606de": "st_CAS_M_a7ac1ffc",  # Malefactor
    "st_CAS_M_0bc023ef": "st_CAS_M_fd0b9514",  # Mandate
    "st_CAS_M_84cc9e0f": "st_CAS_M_6f6c3614",  # Mane
    "st_CAS_M_51b07191": "st_CAS_M_1d1cfc04",  # Mania
    "st_CAS_M_e9702455": "st_CAS_M_39c99ff2",  # Maniac
    "st_CAS_M_2072123b": "st_CAS_M_85bec1ff",  # Manifest
    "st_CAS_M_261a53aa": "st_CAS_M_11cfd3ea",  # Mallet
    "st_CAS_M_53dfe799": "st_CAS_M_3ac03595",  # Manage
    "st_CAS_M_fe922b51": "st_CAS_M_35cb56ff",  # Manfully
    "st_CAS_M_06e43bdd": "st_CAS_M_0fafb991",  # Manger
    "st_CAS_M_bc90fd5a": "st_CAS_M_e559d025",  # Manhood
    "st_CAS_M_3b68e9ce": "st_CAS_M_640084b2",  # Manliness
    "st_CAS_M_d4399b7f": "st_CAS_M_7c3d8b2a",  # Mantle
    "st_CAS_M_4a2a871d": "st_CAS_M_e1b7c3d4",  # Many
    "st_CAS_M_bcf699a8": "st_CAS_M_a3d9e5f6",  # Mar
    "st_CAS_M_897c3a05": "st_CAS_M_c5fba718",  # Marble
    "st_CAS_M_9b8d4c42": "st_CAS_M_6d932cd0",  # Manner
    "st_CAS_M_af4ad6c4": "st_CAS_M_a9jfe15c",  # Margin
    "st_CAS_M_36088e43": "st_CAS_M_dcmji48f",  # Maritime
}
REASON = "casalis_duplicate"


def pos_items(label):
    if label.startswith("="):  # no label printed: "=noun" gives the tag alone
        return [_item(label[1:], [], None)]
    if " and " in label:  # "n. and v.": one item per class
        return [it for part in label.split(" and ") for it in pos_items(part)]
    tag, feats = _POS[label]
    return [_item(tag, feats, label)]


def load_rows(path=DATA):
    rows = []
    for line in open(path, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        eid, page, en, pos, st, gloss = line.rstrip("\n").split("\t")
        rows.append(dict(entry_id=eid, page=int(page), english=en, pos=pos, sesotho=st, gloss=gloss))
    return rows


def held_pages(path=HELD):
    """Held entry ID -> the PDF pages it was staged from."""
    with open(path, encoding="utf-8") as f:
        return {x["entry_id"]: x["pdf_pages"] for x in json.load(f)}


def check_new_id(r, held):
    """Raise unless row `r` may add an entry under its ID."""
    eid, page = r["entry_id"], r["page"]
    if eid in LEGACY_ID_PAGE_MISMATCH:
        return
    if eid.startswith("st_CAS_M_") and page in LEGACY_M_PAGES:
        return
    if eid in held:
        if page not in held[eid]:
            raise ValueError(f"{eid}: held for p. {held[eid]}, but {r['english']!r} is on p. {page}")
        return
    m = _PAGE_ID.fullmatch(eid)
    if m is None:
        raise ValueError(f"{eid}: not in the lexicon, not held, not a new ID")
    if int(m.group(1)) != page:
        raise ValueError(f"{eid}: new ID for p. {m.group(1)}, but {r['english']!r} is on p. {page}")


def _terms(existing, base):
    """Keep corpus variants added after the base term, replacing a stale base."""
    existing = existing or []
    return existing if existing and existing[0] == base else [base]


def _fill(e, r):
    e["headword_english"] = r["english"]
    e["pos"] = pos_items(r["pos"])
    e["headword_sesotho"] = [{"orthographic": r["sesotho"], "tone_marked": "", "ipa": "", "tone_pattern": ""}]
    e["syllables"] = [r["sesotho"]]
    if e["pos"][0]["tag"] != "noun":
        e["morphology"]["noun_class"] = "unknown"
    s = e["senses"][0]
    s["definition_en"] = r["gloss"]
    s["sesotho_term"] = _terms(s.get("sesotho_term"), r["sesotho"])
    s["gloss_source"] = SOURCE.format(r["page"])


def _new(r):
    e = {"entry_id": r["entry_id"], "headword_english": "", "pos": [], "headword_sesotho": [], "syllables": [],
         "morphology": {"root": "", "derivation": DERIVATION, "noun_class": "unknown"},
         "senses": [{"sense_id": r["entry_id"] + ".sense_1", "definition_en": "", "sesotho_term": []}],
         "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []}}
    _fill(e, r)
    return e


def apply(lexicon, rows, held):
    """Return (lexicon, changed ids). Safe to re-run. `held` is held_pages()."""
    by_id = {e["entry_id"]: e for e in lexicon}
    changed, after = [], {}
    prev = None
    senses = {s["sense_id"]: s for e in lexicon for s in e["senses"]}
    for r in rows:
        eid = r["entry_id"]
        if eid in LEX_DUPLICATES:  # already removed from lexicon; nothing to do
            continue
        if eid.endswith("_s1"):  # a Casalis sense merged into another entry
            s = senses[eid[:-3] + ".sense_1"]
            new = dict(s, definition_en=r["gloss"], gloss_source=SOURCE.format(r["page"]),
                       sesotho_term=_terms(s.get("sesotho_term"), r["sesotho"]))
            if new != s:
                s.update(new)
                changed.append(eid)
            continue
        e = by_id.get(eid)
        if e is None:
            check_new_id(r, held)
            e = _new(r)
            after.setdefault(prev, []).append(e)
            by_id[eid] = e
            changed.append(eid)
        else:
            if len(e["senses"]) != 1:
                raise ValueError(f"{eid}: has {len(e['senses'])} senses")
            before = json.dumps(e, sort_keys=True)
            _fill(e, r)
            if json.dumps(e, sort_keys=True) != before:
                changed.append(eid)
        prev = eid
    for dup, host in LEX_DUPLICATES.items():
        if dup in by_id:
            by_id[host].setdefault("merged_from", []).append(dup)
            changed.append(dup)
    lexicon = [e for e in lexicon if e["entry_id"] not in LEX_DUPLICATES]
    for dup, host in DUPLICATES.items():
        e = by_id[host]
        if dup not in e.get("merged_from", []):
            e.setdefault("merged_from", []).append(dup)
            changed.append(dup)
    if not after:
        return lexicon, changed
    out = []

    def place(e):
        out.append(e)
        for new in after.get(e["entry_id"], []):  # new entries in a row follow each other
            place(new)

    for e in lexicon:
        place(e)
    placed = {e["entry_id"] for e in out}
    out += [e for es in after.values() for e in es if e["entry_id"] not in placed]
    return out, changed


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    with open(args.lexicon, encoding="utf-8") as f:
        lexicon = json.load(f)
    n = len(lexicon)
    dropped = [dict(e, removed_reason=REASON) for e in lexicon if e["entry_id"] in LEX_DUPLICATES]
    lexicon, changed = apply(lexicon, load_rows(), held_pages())
    print(f"Lexicon {n} -> {len(lexicon)}; wrote {len(changed)} entries.")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    shutil.copy2(args.lexicon, bdir)
    with open(args.lexicon, "w", encoding="utf-8") as f:
        json.dump(lexicon, f, indent=2, ensure_ascii=False)
        f.write("\n")
    if dropped:
        with open(args.removed, encoding="utf-8") as f:
            removed = json.load(f)
        shutil.copy2(args.removed, bdir)
        with open(args.removed, "w", encoding="utf-8") as f:
            json.dump(removed + dropped, f, indent=2, ensure_ascii=False)
            f.write("\n")
        print(f"Recorded {len(dropped)} duplicates in {args.removed}.")
    print(f"Backed up to {bdir}; wrote {args.lexicon}.")


if __name__ == "__main__":
    main()
