"""Canonical part-of-speech tags for the lexicon.

Each POS item is stored as:
    {"tag": <word class>, "full": <label>, "features": [...], "source_tag": <raw>}

`tag` is one of TAGS. `features` (optional) keeps grammatical detail the
historical dictionaries record, e.g. "v. t." -> verb + ["transitive"].
`source_tag` (optional) keeps the original abbreviation when it differs from
`tag`, so nothing from the source is lost.
"""
import re
from typing import Dict, List

TAGS = [
    "noun", "verb", "adjective", "adverb", "pronoun", "preposition",
    "conjunction", "interjection", "particle", "prefix", "unknown",
]

FEATURES = [
    "transitive", "intransitive", "reflexive", "passive", "perfect",
    "subjunctive", "proper", "phrase", "locative", "possessive", "negative",
]

_CLASS = {
    "n": "noun", "noun": "noun",
    "v": "verb", "verb": "verb",
    "adj": "adjective", "adjective": "adjective",
    "adv": "adverb", "adverb": "adverb",
    "pron": "pronoun", "pronoun": "pronoun",
    "prep": "preposition", "preposition": "preposition",
    "conj": "conjunction", "conjunction": "conjunction",
    "interj": "interjection", "interjection": "interjection",
    "part": "particle", "particle": "particle",
    "prefix": "prefix",
    "unknown": "unknown",
}

# Qualifier words found after the class abbreviation. In the historical
# dictionaries "v. n." is verbum neutrum, i.e. intransitive.
_FEATURE = {
    "t": "transitive", "transitive": "transitive",
    "n": "intransitive", "neuter": "intransitive", "intransitive": "intransitive",
    "r": "reflexive", "reflexive": "reflexive",
    "pass": "passive", "passive": "passive",
    "perf": "perfect", "perfect": "perfect",
    "subj": "subjunctive", "subjunctive": "subjunctive",
    "prop": "proper", "proper": "proper",
    "phrase": "phrase", "phr": "phrase",
    "locative": "locative",
    "possessive": "possessive",
    "negation": "negative", "negative": "negative",
}
_NOISE = {"of"}


def _words(text: str) -> List[str]:
    return [w for w in re.split(r"[\s.()]+", text.lower()) if w]


def _label(tag: str, features: List[str]) -> str:
    return tag.capitalize() + (f" ({', '.join(features)})" if features else "")


def _parse_one(raw: str, full_hint: str = "") -> Dict:
    words = _words(raw)
    tag = _CLASS.get(words[0], "unknown") if words else "unknown"
    feats = []
    for w in words[1:]:
        f = _FEATURE.get(w)
        if f and f not in feats:
            feats.append(f)
        elif not f and w not in _NOISE:
            tag = "unknown"  # unrecognised qualifier: don't guess
    # Some sources only put the qualifier in the long label,
    # e.g. {"tag": "pronoun", "full": "Pronoun (Possessive)"}.
    m = re.search(r"\(([^)]+)\)", full_hint or "")
    if m:
        f = _FEATURE.get(m.group(1).strip().lower())
        if f and f not in feats:
            feats.append(f)
    item = {"tag": tag, "full": _label(tag, feats)}
    if feats:
        item["features"] = feats
    if raw.strip().lower() != tag:
        item["source_tag"] = raw.strip()
    return item


def canonicalize_pos(value) -> List[Dict]:
    """Normalise a POS value (string, list of strings, or list of dicts).

    Combined tags such as "v. / n." or "n., v." become one item per class.
    """
    if isinstance(value, (str, dict)):
        value = [value]
    if not isinstance(value, list):
        return []
    out: List[Dict] = []
    for item in value:
        if isinstance(item, dict):
            if item.get("tag") in TAGS and item.get("source_tag"):
                raw, hint = item["source_tag"], ""  # already canonical: re-derive
            else:
                raw, hint = str(item.get("tag", "")), str(item.get("full", ""))
        elif isinstance(item, str):
            raw, hint = item, ""
        else:
            continue
        for part in re.split(r"[/,]", raw):
            if not part.strip():
                continue
            parsed = _parse_one(part, hint)
            if parsed["tag"] == "unknown" and part.strip().lower() == "unknown":
                parsed.pop("source_tag", None)
            same = next((p for p in out if p["tag"] == parsed["tag"]
                         and p.get("features") == parsed.get("features")), None)
            if same is None:
                out.append(parsed)
    # "unknown" adds nothing when a real class is present.
    if any(p["tag"] != "unknown" for p in out):
        out = [p for p in out if p["tag"] != "unknown"]
    return out
