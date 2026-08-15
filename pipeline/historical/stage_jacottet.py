#!/usr/bin/env python3
"""
stage_jacottet.py
Convert flat Jacottet vocabulary JSON → full lexicon schema entries.
Mirrors the pattern established by stage_mabille_a.py.

Input:
  historical/jacottet/jacottet_nouns_raw.json
  historical/jacottet/jacottet_verbs_raw.json

Output:
  historical/staged/staged_jacottet_final.json

Run from project root:
  python3 pipeline/historical/stage_jacottet.py
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Optional

ENTRY_PREFIX   = "st_JAC_"
DERIVATION_NOUN = "Historical Entry (Jacottet 1906)"
DERIVATION_VERB = "Historical Entry (Jacottet 1906)"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


# ---------------------------------------------------------------------------
# Noun / adjective / adverb staging
# ---------------------------------------------------------------------------

def stage_noun(entry: dict) -> Optional[dict]:
    hw = entry.get("headword", "").strip()
    if not hw:
        return None

    uid      = _hash(f"noun|{hw}|{entry.get('english', '')}")
    entry_id = f"{ENTRY_PREFIX}{uid}"
    sense_id = f"{entry_id}_s1"

    noun_class = entry.get("class")

    morphology = {
        "root":        hw,
        "noun_class":  str(noun_class) if noun_class else None,
        "derivation":  DERIVATION_NOUN,
        "plural":      entry.get("plural"),
        "plural_only": entry.get("plural_only", False),
        "loanword":    entry.get("loanword", False),
        # feminine form — new field absent in prior Casalis/Mabille staging
        "feminine":    entry.get("feminine"),
    }

    pos_val = entry.get("pos", "noun")
    pos_tag = {"noun": "n.", "adjective": "adj.", "adverb": "adv.",
               "noun/adjective": "n./adj.", "preposition": "prep.",
               "conjunction": "conj.", "interjection": "int.",
               "locative": "loc.", "verbal_conjunction": "verb conj.",
               "verbal_particle": "verb part."}.get(pos_val, "n.")

    return {
        "entry_id":        entry_id,
        "headword_english": "",
        "pos":             [{"tag": pos_tag, "full": pos_val}],
        "headword_sesotho": [{
            "orthographic":  hw,
            "tone_marked":   "",
            "ipa":           "",
            "tone_pattern":  "",
        }],
        "syllables":       [],
        "morphology":      morphology,
        "senses":          [{
            "sense_id":      sense_id,
            "definition_en": entry.get("english", "").strip(),
            "sesotho_term":  [hw],
        }],
        "thesaurus":       {},
        "source":          entry.get("source", "jacottet_1906"),
        "cross_refs":      entry.get("cross_refs", []),
    }


# ---------------------------------------------------------------------------
# Verb staging
# ---------------------------------------------------------------------------

def stage_verb(entry: dict) -> Optional[dict]:
    stem = entry.get("stem", "").strip()
    if not stem:
        return None

    infinitive = f"ho {stem}"
    uid        = _hash(f"verb|{stem}|{entry.get('english', '')}")
    entry_id   = f"{ENTRY_PREFIX}{uid}"
    sense_id   = f"{entry_id}_s1"

    trans   = entry.get("transitivity") or ""
    species = entry.get("species") or []
    perfect = entry.get("perfect")

    derivation_parts = [DERIVATION_VERB]
    if trans:
        derivation_parts.append(f"transitivity:{trans}")
    if species:
        derivation_parts.append(f"species:{','.join(species)}")
    if perfect:
        derivation_parts.append(f"perfect:{perfect}")

    morphology = {
        "root":         stem,
        "noun_class":   None,
        "derivation":   "; ".join(derivation_parts),
        "perfect":      perfect,
        "transitivity": trans,
        "species":      species,
    }

    gloss = entry.get("english", "").strip()
    if entry.get("cross_ref") and not gloss:
        gloss = f"See: {entry['cross_ref']}"

    return {
        "entry_id":         entry_id,
        "headword_english":  "",
        "pos":              [{"tag": "v.", "full": "verb"}],
        "headword_sesotho": [{
            "orthographic":  infinitive,
            "tone_marked":   "",
            "ipa":           "",
            "tone_pattern":  "",
        }],
        "syllables":        [],
        "morphology":       morphology,
        "senses":           [{
            "sense_id":      sense_id,
            "definition_en": gloss,
            "sesotho_term":  [infinitive],
        }],
        "thesaurus":        {},
        "source":           entry.get("source", "jacottet_1906"),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--nouns",  default="historical/jacottet/jacottet_nouns_raw.json")
    ap.add_argument("--verbs",  default="historical/jacottet/jacottet_verbs_raw.json")
    ap.add_argument("--output", default="historical/staged/staged_jacottet_final.json")
    args = ap.parse_args()

    staged  = []
    skipped = 0

    for path, fn, label in [
        (args.nouns, stage_noun, "nouns/adj/adv"),
        (args.verbs, stage_verb, "verbs"),
    ]:
        p = Path(path)
        if not p.exists():
            print(f"ERROR: {p} not found — run extract_jacottet_vocab.py first", file=sys.stderr)
            sys.exit(1)
        with open(p, encoding="utf-8") as f:
            entries = json.load(f)
        n_before = len(staged)
        for entry in entries:
            result = fn(entry)
            if result:
                staged.append(result)
            else:
                skipped += 1
        print(f"  {label}: {len(staged) - n_before} staged")

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(staged, f, indent=2, ensure_ascii=False)

    print(f"\nStaged: {len(staged)} entries → {out_path}  (skipped {skipped})")
    print("Preview (first 5):")
    for e in staged[:5]:
        hw  = e["headword_sesotho"][0]["orthographic"]
        pos = e["pos"][0]["full"]
        gloss = (e["senses"][0].get("definition_en") or "")[:50]
        print(f"  {e['entry_id']}  {hw:25} ({pos:15})  {gloss}")


if __name__ == "__main__":
    main()
