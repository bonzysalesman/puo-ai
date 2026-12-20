"""Phase 3: mint one lexical entry per Sesotho word, keyed by its stem.

Inputs: lexicon.json, source_records.json, equivalents.json.
Outputs:

* ``data/lexical_entries.json``  one entry per Sesotho word: lemma, part of
                                 speech, status, the source records that
                                 evidence it, its printed forms and its senses.
* ``data/equivalent_links.json`` each English-Sesotho equivalent linked to the
                                 lexical entries its Sesotho matches.
* ``data/review_queue.json``     groupings that need a lexicographer's call.

``data/review_decisions.json`` (input, hand-kept) holds the calls already made
on that queue; they are applied after grouping.

Rules (decided 19 Dec 2026)

* The lemma is the stem. Verbs and adjective stems are written with a hyphen:
  ``ho rata``, ``Rata`` and ``rata`` all give lemma ``-rata``. Nouns keep their
  full singular form until noun classes are reliable (Phase 4).
* Sesotho-headed records (Mabille, Jacottet, Paroz) are the base. Gemini
  entries take part as unconfirmed drafts: an entry made only of drafts has
  status ``draft_unconfirmed``; it becomes ``attested`` when a printed source
  joins it.
* A meaning given by a Sesotho reader is evidence too, whichever language its
  entry is headed in, so it can attest a word no dictionary prints.
* An entry can hold senses from a dictionary and from the Gemini conversation.
  The conversation's senses form their own draft, so they stay unconfirmed.
* An equivalent that matches nothing as printed is looked up by the modern
  spelling a Sesotho reader confirmed for its entry (khueli -> khoeli). The
  link then says so in ``modern_spelling``.
* Records group by (folded lemma, part of speech). Folding lowercases and drops
  vowel diacritics (tone and vowel-quality marks differ between sources) but
  keeps the caron on š, which marks a different sound.
* When one dictionary prints two separate headwords with the same lemma and
  part of speech, they are homographs: each stays its own entry, and any other
  record with that lemma goes to the review queue rather than being guessed.
* A draft whose part of speech disagrees with every attested entry of the same
  lemma goes to review (Gemini part-of-speech tags are unreliable). The hyphen
  of a stem is ignored here: the draft noun ``ja`` conflicts with ``-ja``.

lexicon.json is unchanged. Safe to run repeatedly.
"""

import argparse
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from build_source_records import model_record_id, model_sense_ids

BASE_SOURCES = {"mabille_sed", "jacottet_1906", "paroz_1946", "legacy_unattributed"}
DRAFT_SOURCES = {"gemini_conversation"}
READER_SOURCE = "sesotho_reader"
STEM_POS = {"verb"}
CARON = "\u030c"


def fold(text: str) -> str:
    """Comparison key: lowercase, vowel diacritics removed, š kept."""
    t = unicodedata.normalize("NFD", (text or "").strip().lower().replace("’", "'"))
    out = []
    for ch in t:
        if unicodedata.combining(ch):
            if ch == CARON and out and out[-1] in "sc":
                out.append(ch)
            continue
        out.append(ch)
    t = unicodedata.normalize("NFC", "".join(out))
    return re.sub(r"\s+", " ", t)


def lemma_of(written: str, pos: str) -> Tuple[str, Optional[str]]:
    """Return (lemma, citation form or None) for a printed headword."""
    w = re.sub(r"\s+", " ", (written or "").strip().rstrip(".,;"))
    citation = None
    m = re.match(r"^(ho|hō|hŏ)\s+(.+)$", w, re.I)
    if m and pos == "verb":
        citation, w = w, m.group(2)
    if pos in STEM_POS or w.startswith("-"):
        stem = w.lstrip("-")
        if " " in stem:  # phrasal verb, e.g. "nesa pula": keep the phrase
            return stem.lower() if stem[:1].isupper() and stem[1:2].islower() else stem, citation
        return "-" + stem[:1].lower() + stem[1:], citation
    return (w[:1].lower() + w[1:]) if w[:1].isupper() and w[1:2].islower() else w, citation


def _primary_pos(entry: Dict) -> str:
    tags = [p.get("tag") for p in entry.get("pos", []) if p.get("tag")]
    return tags[0] if tags else "unknown"


def _hid(*parts: str) -> str:
    return "le_" + hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:16]


def collect_units(lexicon: List[Dict], records: List[Dict]) -> List[Dict]:
    """One unit per Sesotho-headed or draft record that can become an entry."""
    entries = {e["entry_id"]: e for e in lexicon}
    extra = defaultdict(list)  # second-source records for multi-source entries
    for r in records:
        if r["status"] == "current" and "__" in r["record_id"] and r["source_id"] not in DRAFT_SOURCES:
            extra[r["entry_id"]].append(r["record_id"])
    units = []
    for r in records:
        from_model = r["record_id"] == model_record_id(r["entry_id"])
        if r["status"] != "current" or ("__" in r["record_id"] and not from_model):
            continue
        sid = r["source_id"]
        is_draft = sid in DRAFT_SOURCES
        if not is_draft and sid != READER_SOURCE and not (sid in BASE_SOURCES and r["direction"] == "st_to_en"):
            continue
        e = entries[r["entry_id"]]
        forms = [f.get("orthographic", "") for f in e.get("headword_sesotho", []) if f.get("orthographic", "").strip()]
        if not forms:
            continue
        pos = _primary_pos(e)
        lemma, citation = lemma_of(forms[0], pos)
        if not fold(lemma).strip("-"):
            continue
        model_senses = model_sense_ids(e)
        # Confirmed modern spellings belong to the dictionary's printed text.
        modern = {} if from_model else {m["printed"]: m["modern"] for m in e.get("modern_spellings", []) or []}
        written = [{"written": f, "spelling": "printed"} for f in forms]
        for printed, mod in modern.items():
            written.append({"written": mod, "spelling": "pems", "variant_of": printed})
        units.append({
            "record_ids": [r["record_id"]] + ([] if from_model else extra.get(e["entry_id"], [])),
            "source_id": sid,
            "draft": is_draft,
            "entry_id": e["entry_id"],
            "pos": pos,
            "lemma": lemma,
            "key": fold(lemma),
            "citation": citation,
            "forms": written,
            "sense_ids": model_senses if from_model else
                         [s["sense_id"] for s in e.get("senses", []) if s["sense_id"] not in model_senses],
        })
    return units


def _merge(units: List[Dict], homograph: Optional[int] = None) -> Dict:
    attested = [u for u in units if not u["draft"]]
    lead = (attested or units)[0]
    # One form per written text; every record that prints it is listed.
    forms: Dict[str, Dict] = {}
    for u in units:
        found = list(u["forms"])
        if u["citation"]:
            found.append({"written": u["citation"], "spelling": "citation"})
        for f in found:
            slot = forms.setdefault(f["written"], {k: v for k, v in f.items()} | {"record_ids": []})
            if u["record_ids"][0] not in slot["record_ids"]:
                slot["record_ids"].append(u["record_ids"][0])
    forms_list = sorted(forms.values(), key=lambda f: (f["spelling"] != "printed", f["written"]))
    ids = sorted(r for u in units for r in u["record_ids"])
    entry = {
        "lexical_entry_id": _hid(lead["key"], lead["pos"], str(homograph or 0), ids[0]),
        # PEMS does not mark tone, so the lemma is the unmarked stem; the
        # marked spellings are kept as forms.
        "lemma": lead["key"],
        "lemma_key": lead["key"],
        "pos": lead["pos"],
        "status": "attested" if attested else "draft_unconfirmed",
        "record_ids": ids,
        "source_ids": sorted({u["source_id"] for u in units}),
        "forms": forms_list,
        "sense_ids": [s for u in units for s in u["sense_ids"]],
        "from_entries": sorted({u["entry_id"] for u in units}),
    }
    unconfirmed = [s for u in units if u["draft"] for s in u["sense_ids"]]
    if unconfirmed:
        # Senses written by the model stay unconfirmed even in an attested entry.
        entry["unconfirmed_sense_ids"] = unconfirmed
    if homograph:
        entry["homograph"] = homograph
    return entry


def group_units(units: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
    by_key_pos: Dict[Tuple[str, str], List[Dict]] = defaultdict(list)
    for u in units:
        by_key_pos[(u["key"], u["pos"])].append(u)
    # Keyed without the stem hyphen, which only verbs and adjective stems carry.
    attested_pos_by_key: Dict[str, set] = defaultdict(set)
    for (key, pos), us in by_key_pos.items():
        if any(not u["draft"] for u in us):
            attested_pos_by_key[key.lstrip("-")].add(pos)

    entries, queue = [], []
    for (key, pos), us in sorted(by_key_pos.items()):
        attested = [u for u in us if not u["draft"]]
        drafts = [u for u in us if u["draft"]]
        attested_pos = attested_pos_by_key.get(key.lstrip("-"), set())
        if not attested and attested_pos and pos not in attested_pos:
            for u in drafts:
                queue.append({
                    "reason": "draft_pos_differs",
                    "entry_id": u["entry_id"],
                    "lemma": u["lemma"],
                    "pos": pos,
                    "attested_pos": sorted(attested_pos),
                })
            continue
        per_source = defaultdict(list)
        for u in attested:
            per_source[u["source_id"]].append(u)
        homograph_src = [s for s, v in per_source.items() if len(v) > 1]
        if not homograph_src:
            entries.append(_merge(us))
            continue
        anchor = sorted(homograph_src)[0]
        made = []
        for i, u in enumerate(sorted(per_source[anchor], key=lambda x: x["entry_id"]), start=1):
            made.append(_merge([u], homograph=i))
        entries.extend(made)
        for u in us:
            if u["source_id"] == anchor and not u["draft"]:
                continue
            queue.append({
                "reason": "homograph_assignment",
                "entry_id": u["entry_id"],
                "lemma": u["lemma"],
                "pos": pos,
                "candidates": [m["lexical_entry_id"] for m in made],
            })
    return entries, queue


def _absorb(entry: Dict, units: List[Dict]) -> Dict:
    """Merge units into an existing entry, keeping its id."""
    keep = entry["lexical_entry_id"]
    members = entry.pop("_units")
    merged = _merge(members + units, homograph=entry.get("homograph"))
    merged["lexical_entry_id"] = keep
    merged["_units"] = members + units
    return merged


def apply_decisions(entries: List[Dict], queue: List[Dict], units: List[Dict],
                    decisions: List[Dict]) -> Tuple[List[Dict], List[Dict], List[Dict]]:
    """Apply a lexicographer's review decisions to the grouped entries.

    Decisions name their targets by source entry id (stable across rebuilds),
    never by generated lexical entry id. Returns (entries, queue, problems):
    a decision whose record or target is not where it should be is reported,
    and its queue item stays open.
    """
    # One source entry can give two units: a dictionary's or reader's, and the model's.
    by_entry = defaultdict(list)
    for u in units:
        by_entry[u["entry_id"]].append(u)
    for e in entries:
        e["_units"] = [u for x in e["from_entries"] for u in by_entry[x]]
    owner = {x: i for i, e in enumerate(entries) for x in e["from_entries"]}
    queued = {q["entry_id"]: q for q in queue}
    problems, separate = [], defaultdict(list)
    removed: set = set()
    for d in decisions:
        eid = d["entry_id"]
        if d["decision"] == "undecided":
            continue
        # A reader can also move a record that was never queued, if it is an
        # entry of its own: that entry then goes.
        alone = (d.get("queue_reason") == "reader_request" and d["decision"] == "assign"
                 and eid in owner and entries[owner[eid]]["from_entries"] == [eid])
        if eid not in by_entry or (eid not in queued and not alone):
            problems.append({"entry_id": eid, "problem": "not_in_queue"})
            continue
        own = by_entry[eid]
        if d["decision"] == "remove":
            pass  # the record stays in lexicon.json but forms no entry
        elif d["decision"] == "separate":
            separate[(own[0]["key"], own[0]["pos"])].extend(own)
        elif d["decision"] in ("assign", "merge_duplicates"):
            wanted = d.get("target_entry_ids", [])
            if not wanted or any(t not in owner for t in wanted):
                problems.append({"entry_id": eid, "problem": "target_missing"})
                continue
            targets = sorted({owner[t] for t in wanted})
            if alone:
                if owner[eid] in targets:
                    problems.append({"entry_id": eid, "problem": "target_is_itself"})
                    continue
                removed.add(owner[eid])
            base, rest = targets[0], targets[1:]
            extra = [u for i in rest for u in entries[i]["_units"]]
            entries[base] = _absorb(entries[base], extra + own)
            if rest:  # duplicates merged: no longer separate homographs
                entries[base].pop("homograph", None)
            for i in rest:
                removed.add(i)
                for x in entries[i]["from_entries"]:
                    owner[x] = base
            for x in entries[base]["from_entries"]:
                owner[x] = base
        else:
            problems.append({"entry_id": eid, "problem": "unknown_decision"})
            continue
        queued.pop(eid, None)
    out = [e for i, e in enumerate(entries) if i not in removed]
    for (_, _), us in sorted(separate.items(), key=lambda kv: kv[0]):
        out.append(_merge(us))
    for e in out:
        e.pop("_units", None)
    # Entries that share a lemma and part of speech are homographs: number
    # them all (existing numbers first, then new separate words), and drop the
    # number where only one is left.
    siblings = defaultdict(list)
    for e in out:
        siblings[(e["lemma_key"], e["pos"])].append(e)
    for group in siblings.values():
        if len(group) == 1:
            group[0].pop("homograph", None)
            continue
        ordered = sorted(group, key=lambda x: (x.get("homograph") is None, x.get("homograph") or 0, x["lexical_entry_id"]))
        for n, e in enumerate(ordered, start=1):
            e["homograph"] = n
    notes = {d["entry_id"]: d["note"] for d in decisions if d.get("note")}
    for e in out:
        found = [notes[x] for x in e["from_entries"] if x in notes]
        if found:
            e["review_notes"] = found
    return out, [q for q in queue if q["entry_id"] in queued], problems


def confirmed_spellings(lexicon: List[Dict]) -> Dict[str, Dict[str, str]]:
    """entry_id -> {printed word: modern spelling}, lowercase."""
    return {e["entry_id"]: {m["printed"].lower(): m["modern"].lower() for m in e["modern_spellings"]}
            for e in lexicon if e.get("modern_spellings")}


def link_equivalents(equivalents: List[Dict], entries: List[Dict],
                     modern: Optional[Dict[str, Dict[str, str]]] = None) -> List[Dict]:
    by_key = defaultdict(list)
    for e in entries:
        by_key[e["lemma_key"]].append(e)
    links = []
    for q in equivalents:
        if "looks_english" in q.get("flags", []):
            continue
        if q.get("stem_hint"):
            how, word = "stem", q["stem_hint"].lstrip("-")
        elif q["st_kind"] == "word":
            how, word = "word", q["st_text"]
        else:
            continue

        def candidates(w: str) -> List[Dict]:
            stems = by_key.get("-" + fold(w), [])
            if how == "stem":
                return [e for e in stems if e["pos"] == "verb"]
            return by_key.get(fold(w), []) + stems

        cands, spelling = candidates(word), None
        if not cands:
            spelling = (modern or {}).get(q["entry_id"], {}).get(word.lower())
            cands = candidates(spelling) if spelling else []
        if not cands:
            continue
        links.append({
            "equivalent_id": q["equivalent_id"],
            "lexical_entry_ids": sorted({c["lexical_entry_id"] for c in cands}),
            "match": how,
            "ambiguous": len({c["lexical_entry_id"] for c in cands}) > 1,
            **({"modern_spelling": spelling} if spelling else {}),
        })
    return links


def build(lexicon, records, equivalents, decisions=None):
    units = collect_units(lexicon, records)
    entries, queue = group_units(units)
    if decisions:
        entries, queue, problems = apply_decisions(entries, queue, units, decisions)
        if problems:
            raise ValueError(f"review decisions could not be applied: {problems[:5]}")
    links = link_equivalents(equivalents, entries, confirmed_spellings(lexicon))
    return units, entries, queue, links


def _dump(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--data-dir", default="data")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    d = a.data_dir
    load = lambda n: json.load(open(f"{d}/{n}", encoding="utf-8"))
    try:
        decisions = load("review_decisions.json")["decisions"]
    except FileNotFoundError:
        decisions = []
    units, entries, queue, links = build(load("lexicon.json"), load("source_records.json"),
                                         load("equivalents.json"), decisions)
    print(f"Review decisions applied: {sum(d['decision'] != 'undecided' for d in decisions)} "
          f"({sum(d['decision'] == 'undecided' for d in decisions)} left undecided)")

    from collections import Counter
    print(f"Units (records that can form entries): {len(units)} "
          f"({sum(u['draft'] for u in units)} drafts)")
    print(f"Lexical entries: {len(entries)}")
    for k, n in Counter(e["status"] for e in entries).most_common():
        print(f"  {k:18} {n}")
    print(f"  from 2+ records   {sum(len(e['record_ids']) > 1 for e in entries)}")
    print(f"  from 2+ sources   {sum(len(e['source_ids']) > 1 for e in entries)}")
    print(f"  homographs        {sum('homograph' in e for e in entries)}")
    print(f"Review queue: {len(queue)} {dict(Counter(q['reason'] for q in queue))}")
    print(f"Equivalents linked: {len(links)} ({sum(l['ambiguous'] for l in links)} ambiguous) "
          f"by {dict(Counter(l['match'] for l in links))}, "
          f"{sum('modern_spelling' in l for l in links)} through a modern spelling")
    if a.dry_run:
        print("Dry run: nothing written.")
        return
    _dump(entries, f"{d}/lexical_entries.json")
    _dump(links, f"{d}/equivalent_links.json")
    _dump(queue, f"{d}/review_queue.json")


if __name__ == "__main__":
    main()
