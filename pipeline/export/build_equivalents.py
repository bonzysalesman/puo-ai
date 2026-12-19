"""Phase 2: turn English-headed entries into English-Sesotho equivalents.

English-headed entries (Casalis, the legacy entry_ records, the Gemini
conversation) are organised from English to Sesotho. Their Sesotho is a
translation, not a Sesotho headword, and most of them keep those translations
in ``definition_en``. This step reads them out as separate Equivalents so that
Phase 3 can link each one to a Sesotho lexical entry by stem.

Writes:

* ``data/equivalents.json``         one row per Sesotho translation of an
                                    English headword, per sense.
* ``data/equivalents.review.json``  English-headed senses where no Sesotho
                                    could be read out, with the reason.

Nothing in lexicon.json changes. Safe to run repeatedly.
"""

import argparse
import hashlib
import json
import re
from typing import Dict, List, Optional, Tuple

from build_source_records import MODEL_SOURCE, model_record_id, model_sense_ids

# Common English function words: a translation item made mostly of these is
# English that slipped into the Sesotho slot, not Sesotho.
_EN_WORDS = set(
    # "a" and "be" are left out: both are common Sesotho words.
    "the an to of and or is as in on for with by at from it that this which "
    "his her their one who what not are was were has have any some".split()
)
# Concords that open a Sesotho relative/adjectival construction.
_RELATIVE_OPENERS = {"e", "ea", "o", "a", "ba", "li", "le", "se", "bo", "lo", "tse", "tsa", "sa", "la", "ha"}


# Labels the dictionaries print inside a gloss: "sehato; v. ho hata". The dot is
# sometimes lost in the scan; no Sesotho word is "n", "v", "adj" or "adv".
_LABEL = re.compile(
    r"^(v\.?\s*[tin]\.?|(?:n|v|adj|adv)\.?|(?:prep|conj|interj|pron|plur|pl)\.)(?=\s|\(|$)\s*", re.I)


def split_label(text: str) -> Tuple[Optional[str], str]:
    """Return (label, rest): 'v. ho hata' -> ('v.', 'ho hata')."""
    m = _LABEL.match(text)
    if not m:
        return None, text
    return re.sub(r"\s+", " ", m.group(1)).rstrip(".").lower() + ".", text[m.end():].strip()


def _eid(*parts: str) -> str:
    return "eq_" + hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:16]


def split_english(headword: str) -> List[str]:
    return [t.strip() for t in re.split(r"\s*/\s*", headword or "") if t.strip()]


def classify(st_text: str) -> Tuple[str, Optional[str]]:
    """Return (kind, stem_hint). stem_hint follows the stem-as-lemma decision."""
    tokens = st_text.split()
    if not tokens:
        return "empty", None
    first = tokens[0].lower()
    if first in ("ho", "hō") and len(tokens) == 2:
        return "infinitive", "-" + tokens[1].lower()
    if first in ("ho", "hō"):
        return "infinitive_phrase", None
    if len(tokens) >= 2 and first in _RELATIVE_OPENERS and tokens[1].lower().endswith("ng"):
        return "relative", None
    if len(tokens) == 1:
        return "word", None
    return "phrase", None


# Words whose full stop does not end an item.
_ABBREVIATIONS = {"n", "v", "t", "i", "adj", "adv", "prep", "conj", "interj", "pron", "plur", "pl", "sing", "etc"}


def is_reread_casalis(sense: Dict) -> bool:
    """Casalis text read from the page image, whose full stops are really printed.

    The old scans are full of stray stops, and Mabille's glosses are English prose.
    """
    return str(sense.get("gloss_source", "")).startswith("Casalis, read from the page image")


def split_at_stops(text: str) -> str:
    """'lehalapa. lebaleba.' -> 'lehalapa, lebaleba.': a printed stop ends an item.

    It reads as a comma, so the next item keeps the English context, or as a
    semicolon before a new label or bracket: 'khale. v. ho lakatsa'.
    Stops inside brackets, after a label or abbreviation, and in '...' stay.
    """
    out, depth = [], 0
    for i, ch in enumerate(text):
        depth = max(0, depth + (ch == "(") - (ch == ")"))
        if ch == "." and depth == 0 and text[i + 1:i + 2].isspace() and text[i + 1:].strip():
            word = re.search(r"([^\W\d_]*)$", text[:i]).group(1).lower()
            if word not in _ABBREVIATIONS and text[i - 1:i] != ".":
                rest = text[i + 1:].lstrip()
                ch = ";" if rest.startswith("(") or split_label(rest)[0] else ","
        out.append(ch)
    return "".join(out)


def parse_translations(text: str) -> List[Tuple[Optional[str], str]]:
    """Split 'x, y; (context) z' into [(None, x), (None, y), (context, z)]."""
    return [(ctx, st) for ctx, _, st in parse_items(text)]


def parse_items(text: str) -> List[Tuple[Optional[str], Optional[str], str]]:
    """Like parse_translations, with the printed label: (context, label, Sesotho).

    The label is given only for the item it is printed before.
    """
    out = []
    for seg in re.split(r"\s*;\s*", text or ""):
        seg = seg.strip().rstrip(".").strip()
        ctx = None
        seg_label, seg = split_label(seg)  # "v. (to tie up) ho phutha"
        m = re.match(r"^\(([^)]*)\)\s*(.*)$", seg)
        if m:
            ctx, seg = m.group(1).strip() or None, m.group(2)
        for item in _split_outside_brackets(seg):
            item = re.sub(r"\s+", " ", item.strip().rstrip(".").strip(" .")).strip()
            label, item = split_label(item)
            label, seg_label = label or seg_label, None
            if not item:
                continue
            # "to be dissatisfied: ho belaela" -> context "to be dissatisfied"
            m = re.match(r"^([^:]+):\s*(.+)$", item)
            if m and looks_english(m.group(1)) and not looks_english(m.group(2)):
                out.append((m.group(1).strip(), label, m.group(2).strip()))
                continue
            out.append((ctx, label, item))
    return out


def _split_outside_brackets(seg: str) -> List[str]:
    parts, depth, cur = [], 0, []
    for ch in seg:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


def looks_english(item: str) -> bool:
    # Whole words only, accented letters included, so "phatša" is one word.
    words = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", item.lower())
    return bool(words) and sum(w in _EN_WORDS for w in words) / len(words) >= 0.3


def _definition_holds_sesotho(entry: Dict, definition: str) -> bool:
    forms = [f.get("orthographic", "").lower() for f in entry.get("headword_sesotho", [])]
    terms = [t.lower() for s in entry.get("senses", []) for t in s.get("sesotho_term", [])]
    d = (definition or "").lower()
    return any(x and re.search(r"(?<![^\W\d_])" + re.escape(x) + r"(?![^\W\d_])", d)
               for x in forms + terms)


def build(lexicon: List[Dict], records: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
    entries = {e["entry_id"]: e for e in lexicon}
    equivalents, review = [], []
    for rec in records:
        if rec["status"] != "current" or rec["direction"] != "en_to_st" or "__" in rec["record_id"]:
            continue
        entry = entries[rec["entry_id"]]
        model_senses = set(model_sense_ids(entry))
        en_terms = split_english(entry.get("headword_english", ""))
        for sense in entry.get("senses", []):
            record_id, source_id = rec["record_id"], rec["source_id"]
            if sense["sense_id"] in model_senses:
                record_id, source_id = model_record_id(entry["entry_id"]), MODEL_SOURCE
            definition = str(sense.get("definition_en", ""))
            if _definition_holds_sesotho(entry, definition):
                printed = split_at_stops(definition) if is_reread_casalis(sense) else definition
                items = parse_items(printed)
                origin = "definition_en"
            else:
                # English definition (e.g. Gemini entries): the Sesotho is the term list.
                items = [(None, *split_label(t.strip())) for t in sense.get("sesotho_term", []) if t.strip()]
                origin = "sesotho_term"
            kept = 0
            for pos, (ctx, label, st) in enumerate(items):
                kind, stem = classify(st)
                row = {
                    "equivalent_id": _eid(record_id, sense["sense_id"], str(pos), st),
                    "record_id": record_id,
                    "entry_id": entry["entry_id"],
                    "sense_id": sense["sense_id"],
                    "source_id": source_id,
                    "en_terms": en_terms,
                    "st_text": st,
                    "st_kind": kind,
                    "position": pos,
                    "origin": origin,
                }
                if ctx:
                    row["en_context"] = ctx
                if label:
                    row["label"] = label
                if stem:
                    row["stem_hint"] = stem
                if looks_english(st):
                    row["flags"] = ["looks_english"]
                else:
                    kept += 1
                equivalents.append(row)
            if not items:
                review.append({"entry_id": entry["entry_id"], "sense_id": sense["sense_id"],
                               "record_id": record_id, "reason": "no_sesotho_found"})
            elif not kept:
                review.append({"entry_id": entry["entry_id"], "sense_id": sense["sense_id"],
                               "record_id": record_id, "reason": "only_english_found"})
    return equivalents, review


def _dump(obj, path: str):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--data-dir", default="data")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    d = a.data_dir
    with open(f"{d}/lexicon.json", encoding="utf-8") as f:
        lexicon = json.load(f)
    with open(f"{d}/source_records.json", encoding="utf-8") as f:
        records = json.load(f)
    equivalents, review = build(lexicon, records)

    from collections import Counter
    print(f"Equivalents: {len(equivalents)}")
    for k, n in Counter(e["st_kind"] for e in equivalents).most_common():
        print(f"  {k:18} {n}")
    print(f"  with stem hint     {sum('stem_hint' in e for e in equivalents)}")
    print(f"  flagged English    {sum('looks_english' in e.get('flags', []) for e in equivalents)}")
    print(f"Senses sent to review: {len(review)} {dict(Counter(r['reason'] for r in review))}")
    if a.dry_run:
        print("Dry run: nothing written.")
        return
    _dump(equivalents, f"{d}/equivalents.json")
    _dump(review, f"{d}/equivalents.review.json")


if __name__ == "__main__":
    main()
