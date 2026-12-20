"""Re-read the Casalis G-O pages on the page images, held entries included.

The G-O batches were staged from the Internet Archive OCR of
sources/pdfs/englishsothovoca00casauoft.pdf. The entries that reached the
lexicon are garbled too ("kamore o khololiali" for "kamore e khōlōhali",
"(to stop ) ho enia," for "(to stop) ho èma, ho re futla; ..."), and a wrapped
line often swallowed the next entry (Hack inside Habituate, Hair inside
Hailstone). casalis_go_held.py lists the 192 entries that never got in.
The import stopped at O, so every entry from P on (PDF p.176) is added as new.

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
A new entry is refused unless its ID belongs to the row's page: a held ID must
have been staged from that page, and the page in st_CAS_P<page>_ must match.
Reusing another word's held ID would mark that word as read.
Held entries that repeat an entry are listed in DUPLICATES; injected entries
that repeat one in LEX_DUPLICATES, and are recorded as removed. DROP_SENSES
lists second senses that only repeat the entry's first one.

casalis_modern_spellings.tsv (entry_id, printed, modern) gives the modern
spellings a Sesotho reader confirmed; they go into the entry's modern_spellings
and the text stays as printed.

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
from mark_ho_verbs import mark  # noqa: E402

DATA = "historical/casalis/casalis_go_read.tsv"
HELD = "historical/casalis/casalis_go_held.json"
MODERN = "historical/casalis/casalis_modern_spellings.tsv"
SOURCE = "Casalis, read from the page image, PDF p.{}"
DERIVATION = "Historical Entry (Casalis, re-read)"
_PAGE_ID = re.compile(r"st_CAS_P(\d+)_[0-9a-f]{8}")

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
    "excl.": ("interjection", []),
    "pron.": ("pronoun", []),
    "pron. poss.": ("pronoun", ["possessive"]),
    "poss. pron.": ("pronoun", ["possessive"]),
    "pers. pron.": ("pronoun", []),
    "recip. pron.": ("pronoun", []),  # Ourselves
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
    "st_CAS_M_32eebcb9": "st_CAS_M_e478aacc",  # Magistrate
    "st_CAS_M_c45cee37": "st_CAS_M_146a67cf",  # Maize
    "st_CAS_M_efdddd96": "st_CAS_M_5d98f62f",  # Malign
    "st_CAS_M_c06e872c": "st_CAS_M_9ec3e127",  # Manners
    "st_CAS_M_e4b01868": "st_CAS_M_cc19675f",  # Mast
    "st_CAS_M_a7ac1ffc": "st_CAS_M_29ad0206",  # Master
    "st_CAS_M_f46b1226": "st_CAS_M_aa810d49",  # Mastery
    "st_CAS_M_1e5f328c": "st_CAS_M_29e2019b",  # Mastiff
    "st_CAS_M_485cdd21": "st_CAS_M_1e80f8f9",  # Matchless
    "st_CAS_M_11cfd3ea": "st_CAS_M_4f3513f7",  # Matter
    "st_CAS_M_81ba00ae": "st_CAS_M_66e7a628",  # Meadow
    "st_CAS_M_647a91f0": "st_CAS_M_a74eafa2",  # Membrane
    "st_CAS_M_506b68cd": "st_CAS_M_43148dd0",  # Mental
    "st_CAS_M_81e6667b": "st_CAS_M_eeeb5895",  # Mercenary
    "st_CAS_M_6f6c3614": "st_CAS_M_c19141ff",  # "MilUr" = Miller
    "st_CAS_M_3db143b2": "st_CAS_M_111ed113",  # "Mifchievous" = Mischievous
    "st_CAS_M_35cb56ff": "st_CAS_M_5a917bdd",  # "Missio" = Mission
    "st_CAS_M_0fafb991": "st_CAS_M_0a516506",  # "Misspelt" = Misspel
    "st_CAS_M_d5184beb": "st_CAS_M_6110bf7c",  # "Misapend" = Misspend
    "st_CAS_M_e559d025": "st_CAS_M_915e4819",  # "Moa" = Moan
    "st_CAS_M_39c99ff2": "st_CAS_M_1d1cfc04",  # "McnasterJj" = Monastery
    "st_CAS_M_85bec1ff": "st_CAS_M_152f4531",  # "Mftrbiff" = Morbid
    "st_CAS_M_54d44cbe": "st_CAS_M_29730f97",  # "Motlier" = Mother
    "st_CAS_M_b461746e": "st_CAS_M_839cec50",  # "Mulhcrnj" = Mulberry
    "st_CAS_M_46ecae89": "st_CAS_M_ecacc339",  # "MultipUcatum" = Multiplication
    "st_CAS_M_640084b2": "st_CAS_M_5f2ee775",  # "Mnltitnde" = Multitude
    "st_CAS_M_6d932cd0": "st_CAS_M_08709433",  # "Mumhley" = Mumble
    "st_CAS_M_360bb7cb": "st_CAS_M_f1144f4f",  # "Minich" = Munch
    "st_CAS_M_9a07aa40": "st_CAS_M_e320e877",  # "Murrnnriinj" = Murmuring
    "st_CAS_M_43dea038": "st_CAS_M_65742275",  # "Mtisic" = Music
    "st_CAS_M_1d324874": "st_CAS_M_94588eec",  # "Musli" = Muslin
    "st_CAS_M_0ad6fb06": "st_CAS_M_0f7c09af",  # "Mysterivus" = Mysterious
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
    "st_CAS_M_668e64bc": "st_CAS_M_4e834dec",  # Maid-servant
    "st_CAS_M_de130a3f": "st_CAS_M_0aad1057",  # "Maase" = Manse
    "st_CAS_M_de678064": "st_CAS_M_879b520b",  # Marrow
    "st_CAS_M_759df290": "st_CAS_M_91da9b50",  # "Misquide" = Misguide
    "st_CAS_M_44e62d27": "st_CAS_M_bf378aa1",  # "Moraly" = Moral
    "st_CAS_M_a2cded52": "st_CAS_M_d90630bb",  # "Mufty" = Musty
    "st_CAS_M_8a69ee6c": "st_CAS_M_9b8d4c42",  # "Munner" = Manner
    "st_CAS_M_fa0c9b2e": "st_CAS_M_906985a7",  # "Murry" = Marry
    "st_CAS_N_5fb4148e": "st_CAS_N_da03cae1",  # "Natio" = Nail
    "st_CAS_N_5656961e": "st_CAS_N_07afb030",  # "Najjc" = Nape
    "st_CAS_N_809f63cf": "st_CAS_N_0f5a3750",  # "Napki" = Napkin
    "st_CAS_N_06239755": "st_CAS_N_e9c38d85",  # "NatuTP" = Nature
    "st_CAS_N_e1b50da8": "st_CAS_N_0960b48f",  # "Neaniess" = Nearness
    "st_CAS_N_b14f50b5": "st_CAS_N_f47c12bd",  # "Near-siglited" = Near-sighted
    "st_CAS_N_5755b522": "st_CAS_N_afbe6902",  # "Nci-cssity" = Necessity
    "st_CAS_N_7ccad9e7": "st_CAS_N_636aa52d",  # "Nech" = Neck
    "st_CAS_N_b06bb641": "st_CAS_N_b7d84c03",  # "Nfighbonr" = Neighbour
    "st_CAS_N_289d7663": "st_CAS_N_6a7047b5",  # "Nrithcr" = Neither
    "st_CAS_N_e1cf3e6c": "st_CAS_N_33df4aae",  # "Nerce" = Nerve
    "st_CAS_N_1547ca41": "st_CAS_N_adfa2dbb",  # "Netlur" = Nether
    "st_CAS_N_0694df11": "st_CAS_N_bdc72b88",  # "NevertheJess" = Nevertheless
    "st_CAS_N_a8109b6a": "st_CAS_N_fa9eb706",  # "Neivness" = Newness
    "st_CAS_N_6d9050b9": "st_CAS_N_27fa8d79",  # Next
    "st_CAS_N_cc262390": "st_CAS_N_7c8ded3c",  # "Nicenetis" = Niceness
    "st_CAS_N_0d40c8a1": "st_CAS_N_c4ef8b23",  # "Nth" = Nib
    "st_CAS_N_79123f8a": "st_CAS_N_c8401134",  # "Noify" = Noisy
    "st_CAS_N_9a3840f7": "st_CAS_N_8afcb1b5",  # "Nnn-attendanre" = Non-attendance
    "st_CAS_N_920c8642": "st_CAS_N_b418c439",  # "Nxmtense" = Nonsense
    "st_CAS_N_4924a6fc": "st_CAS_N_7bf686a4",  # Noon
    "st_CAS_O_90889a39": "st_CAS_O_8dccc79c",  # "Oakf" = Oak
    "st_CAS_O_45c3f6ad": "st_CAS_O_07471822",  # "Ohetity" = Obesity
    "st_CAS_O_5fd7200b": "st_CAS_O_111ff164",  # "Obsei-vation" = Observation
    "st_CAS_O_e26c214a": "st_CAS_O_518588c1",  # "Obstrnction" = Obstruction
    "st_CAS_O_21edddfa": "st_CAS_O_7e38665d",  # "Oceurrence" = Occurrence
    "st_CAS_O_9113bbab": "st_CAS_O_784f0175",  # "Odonr" = Odour
    "st_CAS_O_88348bef": "st_CAS_O_55ba242f",  # "Off'ertory" = Offertory
    "st_CAS_O_32e63868": "st_CAS_O_a65217ed",  # "Offsaddie" = Offsaddle
    "st_CAS_O_d6f09838": "st_CAS_O_c76cf795",  # "Oil-doth" = Oil-cloth
    "st_CAS_O_1c64bd6f": "st_CAS_O_0a400de8",  # "Ome" = Omen
    "st_CAS_O_3a3e228d": "st_CAS_O_778e4a63",  # "Onmisciencc" = Omniscience
    "st_CAS_O_a6652c99": "st_CAS_O_ffcdcb96",  # "Oppreasive" = Oppressive
    "st_CAS_O_1da96a1c": "st_CAS_O_df5a0f0a",  # "Opjtressor" = Oppressor
    "st_CAS_O_ddc76a70": "st_CAS_O_7720bd69",  # "Oratiwi" = Oration
    "st_CAS_O_3616bdba": "st_CAS_O_f8726a7f",  # "Ortlmn" = Ordain
    "st_CAS_O_adc7dbfb": "st_CAS_O_814db742",  # "Ordinatio" = Ordination
    "st_CAS_O_93019dbf": "st_CAS_O_8ebb7a5b",  # "Orthoilnxy" = Orthodoxy
    "st_CAS_O_d325301b": "st_CAS_O_ed0d2d01",  # "Otciliate" = Oscillate
    "st_CAS_O_a65661d9": "st_CAS_O_73da0887",  # "Ostentatio" = Ostentation
    "st_CAS_O_b46b65e0": "st_CAS_O_b60dc6d4",  # "OiUlive" = Outlive
    "st_CAS_O_27130d9e": "st_CAS_O_94252b91",  # "Outmosf" = Outmost
    "st_CAS_O_a915455a": "st_CAS_O_0996a439",  # "Ovei'bearing" = Overbearing
    "st_CAS_O_651ead69": "st_CAS_O_99f05aea",  # "Ovei'do" = Overdo
    "st_CAS_O_2e8d1749": "st_CAS_O_757e9054",  # "Overjimcing" = Overflowing
    "st_CAS_O_bfe93e0f": "st_CAS_O_922c3551",  # "Overheud" = Overhead
    "st_CAS_O_fda35af0": "st_CAS_O_80805226",  # "Overwhflin" = Overwhelm
    "st_CAS_O_d0f78209": "st_CAS_O_52db9d30",  # "Oioe" = Owe
    "st_CAS_O_0943cfd8": "st_CAS_O_71c2bb9a",  # "Oivn" = Own
    "st_CAS_O_8fa913d7": "st_CAS_O_6a1b95d3",  # "Oa-" = Ox
}
# entry: a sense that only repeats its first one ("machini." under Machine).
DROP_SENSES = {
    "st_CAS_M_5133041a": "st_CAS_M_e326da5a.sense_1",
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


def load_modern(path=MODERN):
    """Entry ID -> its modern_spellings list."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            eid, printed, modern = line.rstrip("\n").split("\t")
            out.setdefault(eid, []).append({"printed": printed, "modern": modern})
    return out


def held_pages(path=HELD):
    """Held entry ID -> the PDF pages it was staged from."""
    with open(path, encoding="utf-8") as f:
        return {x["entry_id"]: x["pdf_pages"] for x in json.load(f)}


def check_new_id(r, held):
    """Raise unless row `r` may add an entry under its ID."""
    eid, page = r["entry_id"], r["page"]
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


def _drop_scan_example(sense):
    """Drop an example that only repeats the OCR text this read replaces.

    The staging step filled `example` with "Headword: <OCR definition>" and no
    Sesotho sentence; examples attached from the corpus always have one.
    """
    if not sense.get("example_sesotho"):
        sense.pop("example", None)


def _fill(e, r):
    e["headword_english"] = r["english"]
    e["pos"] = pos_items(r["pos"])
    e["headword_sesotho"] = [{"orthographic": r["sesotho"]}]
    mark(e)  # "ho ..." is a verb, whatever the English word is
    e["syllables"] = [r["sesotho"]]
    if e["pos"][0]["tag"] != "noun":
        e["morphology"]["noun_class"] = "unknown"
    s = e["senses"][0]
    s["definition_en"] = r["gloss"]
    s["sesotho_term"] = _terms(s.get("sesotho_term"), r["sesotho"])
    s["gloss_source"] = SOURCE.format(r["page"])
    _drop_scan_example(s)


def _new(r):
    e = {"entry_id": r["entry_id"], "headword_english": "", "pos": [], "headword_sesotho": [], "syllables": [],
         "morphology": {"root": "", "derivation": DERIVATION, "noun_class": "unknown"},
         "senses": [{"sense_id": r["entry_id"] + ".sense_1", "definition_en": "", "sesotho_term": []}],
         "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []}}
    _fill(e, r)
    return e


def apply(lexicon, rows, held, modern=None):
    """Return (lexicon, changed ids). Safe to re-run.

    `held` is held_pages(), `modern` is load_modern().
    """
    by_id = {e["entry_id"]: e for e in lexicon}
    changed, after = [], {}
    for eid, sid in DROP_SENSES.items():
        e = by_id.get(eid)
        if e and any(s["sense_id"] == sid for s in e["senses"]):
            e["senses"] = [s for s in e["senses"] if s["sense_id"] != sid]
            changed.append(eid)
    prev = None
    senses = {s["sense_id"]: s for e in lexicon for s in e["senses"]}
    for r in rows:
        eid = r["entry_id"]
        if eid in LEX_DUPLICATES:  # already removed from lexicon; nothing to do
            continue
        if eid.endswith("_s1"):  # a Casalis sense merged into another entry
            s = senses[eid[:-3] + ".sense_1"]
            new = dict(s, definition_en=r["gloss"],
                       sesotho_term=_terms(s.get("sesotho_term"), r["sesotho"]),
                       gloss_source=SOURCE.format(r["page"]))
            _drop_scan_example(new)
            if new != s:
                s.clear()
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
    for eid, pairs in (modern or {}).items():
        if by_id[eid].get("modern_spellings") != pairs:
            by_id[eid]["modern_spellings"] = pairs
            changed.append(eid)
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
    lexicon, changed = apply(lexicon, load_rows(), held_pages(), load_modern())
    print(f"Lexicon {n} -> {len(lexicon)}; wrote {len(set(changed))} entries.")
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
