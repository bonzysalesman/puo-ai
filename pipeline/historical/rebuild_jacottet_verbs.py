"""Rebuild the Jacottet (1906) verb entries from the reviewed transcription.

The verb vocabulary (book pp. 211-225) was parsed from a text layer that runs
wrapped lines together, so many entries held several verbs ("ho make": "a fire
betla (betlile), t., to chisel ... bina (binne), t, to sing ...") or half of
one, and about 150 verbs had no entry at all.
historical/jacottet/jacottet_verbs_reviewed.txt is a line-by-line
transcription of the list, checked against the column OCR of the scan and the
page images. This script makes the lexicon match it:

- a live Jacottet verb entry with the same headword keeps its entry_id and
  gets the reviewed gloss, perfect, labels and POS (two entries with one
  headword, e.g. bua "to speak" and bua "to skin", are paired by gloss);
- a garbled entry whose headword is not a verb ("ho make", "ho to") is paired
  with the verb its gloss holds, if that verb has no entry yet;
- every other verb on the list becomes a new entry;
- Jacottet verb entries left over are fragments of the old parse; they move to
  data/lexicon.removed.json (reason "jacottet_verb_list_rebuilt").

Usage:
  python pipeline/historical/rebuild_jacottet_verbs.py [--dry-run]
"""
import argparse
import datetime
import difflib
import hashlib
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fix_jacottet_headwords import _set_headword  # noqa: E402
from fix_paroz_pos import _item  # noqa: E402

REVIEWED = "historical/jacottet/jacottet_verbs_reviewed.txt"
DERIVATION = "Historical Entry (Jacottet 1906)"
SOURCE = "Jacottet 1906, verb list re-read from the page scan, p.{}"
REASON = "jacottet_verb_list_rebuilt"

LABELS = {"t.": "transitive", "tt.": "doubly_transitive", "n.": "neuter", "caus.": "causative",
          "dir.": "directive", "int.": "intensive", "stat.": "stative", "rec.": "reciprocal",
          "inv.": "inversive", "aug.": "augmentative", "ref.": "reflexive", "pass.": "passive",
          "for.": "foreign"}
_LEAD = re.compile(r"^(tt|t|n|caus|dir|int|stat|rec|inv|aug|ref|pass|for)\.\s*,?\s*")
_VARIANT = re.compile(r"^(?:or|and)\s+([^\s(,]+)\s*\(([^)]+)\)\s*,\s*")
_GREETINGS = {"lumelang"}  # "lumela (lumelang), good day! good bye!" is not a perfect
_NOT_INFINITIVE = {"ntse"}  # "ntse, Present of ho 'na"

# Old entries the matching below cannot place by itself: misread headwords too
# short to compare ("ho b": "ūpa (bõpile)", i.e. bôpa) and run-together entries,
# which keep their ID on the verb their misread headword or first line stands for.
PAIR = {
    "st_JAC_6feeb4b8": "bôpa",       # ho b: "ūpa (bõpile ). t., to form, to mould"
    "st_JAC_ef196ff5": "rôka",       # ho v: "õka ( rūkile ), t., to sew"
    "st_JAC_617a948d": "butsoa",     # ho butsou: "to ripen,"
    "st_JAC_6afe6aec": "llisa",      # ho lisa: "to"
    "st_JAC_01a14f9a": "baba",       # ho babu: "to be to be sick bajoa (bajiloe) ..."
    "st_JAC_bac1cb69": "betla",      # ho make: "a fire betla (betlile), t., to chisel ..."
    "st_JAC_1f8470e4": "bofa",       # ho to: "as an aux. it signifies: again ... bofa (bofile) ..."
    "st_JAC_0f0f7ab1": "hlola",      # ho take: "care of hlola (hlotse), n., to remain ..."
    "st_JAC_ab5433f7": "letsa",      # ho cause: "to letsa (letsitse), t., caus., ring ..."
    "st_JAC_84e65985": "phetha",     # ho mebody: ") phetha, t., to phirima to complete ..."
}


def parse(path=REVIEWED):
    """Records {page, stem, perfect, labels, gloss, variants} in book order."""
    out, page = [], None
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            m = re.match(r"#\s*(\d{3})\s*$", line)
            page = int(m.group(1)) if m else page
            continue
        m = re.match(r"(?P<stem>[^(,]+)(?:\((?P<perf>[^)]*)\))?\s*,?\s*(?P<rest>.*)$", line)
        stem, perf, rest = m.group("stem").strip(), m.group("perf"), m.group("rest").strip()
        variants = []
        if " or " in stem:
            stem, alt = stem.split(" or ", 1)
            variants.append(alt.strip())
        vm = _VARIANT.match(rest)
        if vm:
            variants.append(f"{vm.group(1)} ({vm.group(2)})")
            rest = rest[vm.end():]
        greeting = perf in _GREETINGS
        if greeting:
            rest, perf = f"{perf}, {rest}", None
        labels = []
        while True:
            lm = _LEAD.match(rest)
            if not lm:
                break
            labels.append(lm.group(1) + ".")
            rest = rest[lm.end():]
        gloss = rest.strip()
        if variants:
            gloss += "; also " + ", ".join(variants)
        out.append({"page": page, "stem": stem, "perfect": perf, "labels": labels, "gloss": gloss,
                    "greeting": greeting, "line": line})
    return out


def headword(rec):
    return rec["stem"] if rec["greeting"] or rec["stem"] in _NOT_INFINITIVE else f"ho {rec['stem']}"


def pos(rec):
    if rec["greeting"]:
        return [_item("interjection", [], None)]
    labels = set(rec["labels"]) | set(re.findall(r"(?:^|[;,]\s*)(tt|t|n)\.,", rec["gloss"]))
    labels = {x if x.endswith(".") else x + "." for x in labels}
    feats = []
    if labels & {"t.", "tt."}:
        feats.append("transitive")
    if "n." in labels:
        feats.append("intransitive")
    if "ref." in labels:
        feats.append("reflexive")
    if "pass." in labels:
        feats.append("passive")
    return [_item("verb", feats, ", ".join(rec["labels"]) or None)]


def derivation(rec):
    parts = [DERIVATION]
    trans = next((LABELS[x] for x in rec["labels"] if x in ("t.", "tt.", "n.")), None)
    species = [LABELS[x] for x in rec["labels"] if x not in ("t.", "tt.", "n.")]
    if trans:
        parts.append(f"transitivity:{trans}")
    if species:
        parts.append(f"species:{','.join(species)}")
    if rec["perfect"]:
        parts.append(f"perfect:{rec['perfect']}")
    return "; ".join(parts)


def new_id(rec, n):
    return "st_JAC_" + hashlib.md5(f"jacottet verb list {rec['stem']} {rec['page']} {n}".encode()).hexdigest()[:8]


def _norm(s):
    return s.lower().replace("ô", "o").replace("è", "e").strip()


def _words(s):
    return set(re.findall(r"[a-z]{3,}", s.lower()))


def _gloss_score(rec, e):
    text = " ".join(s["definition_en"] for s in e["senses"])
    w = _words(rec["gloss"])
    return len(w & _words(text)) / max(1, len(w))


def is_verb_entry(e):
    return e["entry_id"].startswith("st_JAC_") and e["headword_sesotho"][0]["orthographic"].startswith("ho ")


def pair(records, lexicon):
    """[(record, entry or None)] and the Jacottet verb entries left unpaired."""
    built = _ids_of_built(lexicon)
    verbs = [e for e in lexicon if is_verb_entry(e) or e["entry_id"] in built]
    by_hw = {}
    for e in verbs:
        by_hw.setdefault(_norm(e["headword_sesotho"][0]["orthographic"]), []).append(e)
    taken, pairs = set(), [None] * len(records)
    for eid, stem in PAIR.items():
        e = next((e for e in verbs if e["entry_id"] == eid), None)
        i = next((i for i, r in enumerate(records) if r["stem"] == stem and r["perfect"]), None)
        if e is not None and i is not None:
            pairs[i] = e
            taken.add(eid)
    # 1. same headword; where several records or entries share one headword
    #    (bua "to speak", bua "to skin"), the best gloss matches pair first
    groups = {}
    for i, rec in enumerate(records):
        if pairs[i] is None:
            groups.setdefault(_norm(headword(rec)), []).append(i)
    for hw, idx in groups.items():
        cands = [e for e in by_hw.get(hw, []) if e["entry_id"] not in taken]
        scored = sorted(((_gloss_score(records[i], e), -k, i, e) for k, i in enumerate(idx) for e in cands),
                        key=lambda x: (x[0], x[1]), reverse=True)
        for _, _, i, e in scored:
            if pairs[i] is None and e["entry_id"] not in taken:
                pairs[i] = e
                taken.add(e["entry_id"])
    # 2. leftover entries hold a verb under a misread headword ("ho supu" is supa) or
    #    under a word of its gloss ("ho make": "a fire betla (betlile) ..."): pair by
    #    gloss, backed by a close spelling, the verb's perfect, or a long shared gloss
    left = [e for e in verbs if e["entry_id"] not in taken]
    for e in left:
        text = " ".join(s["definition_en"] for s in e["senses"]).lower()
        old = _norm(e["headword_sesotho"][0]["orthographic"])[3:]
        best, score = None, 0
        for i, rec in enumerate(records):
            if pairs[i] is not None:
                continue
            g = _gloss_score(rec, e)
            sim = difflib.SequenceMatcher(None, old, _norm(rec["stem"])).ratio()
            perfect_in = bool(rec["perfect"]) and rec["perfect"].lower() in text
            if g >= 0.5 and (sim >= 0.6 or perfect_in or (g >= 0.8 and len(_words(rec["gloss"])) >= 4)):
                if g + sim > score:
                    best, score = i, g + sim
        if best is not None:
            pairs[best] = e
            taken.add(e["entry_id"])
    leftover = [e for e in verbs if e["entry_id"] not in taken]
    return list(zip(records, pairs)), leftover


def _ids_of_built(lexicon):
    """Entries this script created (non-infinitive headwords such as lumela, ntse)."""
    return {e["entry_id"] for e in lexicon if e["entry_id"].startswith("st_JAC_")
            and any(str(s.get("gloss_source", "")).startswith("Jacottet 1906, verb list") for s in e["senses"])}


def _new_entry(eid, rec):
    hw = headword(rec)
    return {"entry_id": eid, "headword_english": "", "pos": [],
            "headword_sesotho": [{"orthographic": hw, "tone_marked": "", "ipa": "", "tone_pattern": ""}],
            "syllables": [hw], "morphology": {"root": rec["stem"], "derivation": "", "noun_class": "15"},
            "senses": [{"sense_id": f"{eid}_s1", "definition_en": "", "sesotho_term": [hw]}],
            "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []}}


def apply(lexicon, removed, attestations, records=None):
    """Rebuild in place. Return (lexicon, removed, newly_removed, counts)."""
    records = records if records is not None else parse()
    pairs, leftover = pair(records, lexicon)
    counts = {"updated": 0, "unchanged": 0, "added": 0, "removed": 0}
    new_entries, seen = [], set()
    for n, (rec, e) in enumerate(pairs):
        if e is None:
            eid = new_id(rec, n)
            while eid in seen:
                n += 1000
                eid = new_id(rec, n)
            e = _new_entry(eid, rec)
            new_entries.append(e)
            counts["added"] += 1
        seen.add(e["entry_id"])
        before = json.dumps(e, sort_keys=True)
        if e["headword_sesotho"][0]["orthographic"] != headword(rec):
            _set_headword(e, headword(rec))
        e["morphology"]["root"] = rec["stem"]
        e["morphology"]["derivation"] = derivation(rec)
        e["morphology"]["noun_class"] = "unknown" if rec["greeting"] else "15"
        e["pos"] = pos(rec)
        s = next(s for s in e["senses"] if s["sense_id"].startswith(e["entry_id"]))
        s["definition_en"] = rec["gloss"]
        s["gloss_source"] = SOURCE.format(rec["page"])
        if e not in new_entries:
            counts["updated" if json.dumps(e, sort_keys=True) != before else "unchanged"] += 1
    gone = {e["entry_id"] for e in leftover}
    newly = [dict(e, removed_reason=REASON) for e in leftover]
    counts["removed"] = len(newly)
    gone_senses = {s["sense_id"] for e in leftover for s in e["senses"]}
    attestations[:] = [a for a in attestations if a["sense_id"] not in gone_senses]
    lexicon = [e for e in lexicon if e["entry_id"] not in gone] + new_entries
    return lexicon, removed, newly, counts


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--lexicon", default="data/lexicon.json")
    p.add_argument("--removed", default="data/lexicon.removed.json")
    p.add_argument("--attestations", default="data/attestations.json")
    p.add_argument("--backup-dir", default="backups")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--show-removed", action="store_true")
    args = p.parse_args()
    load = lambda path: json.load(open(path, encoding="utf-8"))  # noqa: E731
    lexicon, removed, att = load(args.lexicon), load(args.removed), load(args.attestations)
    n_lex, n_att = len(lexicon), len(att)
    lexicon, removed, newly, counts = apply(lexicon, removed, att)
    print(f"Jacottet verbs: {counts['updated']} updated, {counts['unchanged']} unchanged, "
          f"{counts['added']} added, {counts['removed']} fragment entries removed")
    print(f"Lexicon {n_lex} -> {len(lexicon)}; attestations {n_att} -> {len(att)}")
    if args.show_removed:
        for e in newly:
            print(f"  - {e['entry_id']} {e['headword_sesotho'][0]['orthographic']:18} | "
                  f"{e['senses'][0]['definition_en'][:70]}")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    bdir = os.path.join(args.backup_dir, datetime.datetime.now().strftime("backup_%Y%m%d_%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    for path in (args.lexicon, args.removed, args.attestations):
        shutil.copy2(path, bdir)
    for path, data in ((args.lexicon, lexicon), (args.removed, removed + newly), (args.attestations, att)):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"Backed up to {bdir}; wrote {args.lexicon}, {args.removed}, {args.attestations}.")


if __name__ == "__main__":
    main()
