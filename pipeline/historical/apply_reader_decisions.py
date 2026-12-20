"""Apply a Sesotho reader's decisions on parts of speech and meanings.

The review queue listed Gemini drafts whose part of speech disagreed with every
printed dictionary, mostly verbs tagged as nouns. A Sesotho reader checked them
on 20 Dec 2026. Their answers are in historical/reader/reader_decisions.tsv:

* the part of speech replaces the draft's tag;
* an English heading replaces the draft's, where the draft's meaning was wrong;
* tone marks the reader gave replace the headword (khopo -> khōpō, "rib");
* each meaning the reader gave becomes a sense cited to the reader, placed
  before the draft's own senses, which stay and remain unconfirmed;
* an ID the lexicon does not have (st_RDR_...) is added as a new entry.

Run `make source-records` afterwards. Safe to run repeatedly.

Usage:
  python pipeline/historical/apply_reader_decisions.py [--dry-run]
"""
import argparse
import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DECISIONS = ROOT / "historical/reader/reader_decisions.tsv"
CITATION = "Sesotho reader, 20 Dec 2026"
# "Interest" was listed as a synonym of "to beget" because both are tsoala.
NOT_SYNONYMS = ("interest / usury", ("to beget / to give birth", "to beget / give birth"))


def load_decisions(path=DECISIONS):
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            eid, word, pos, english, meanings = line.split("\t")
            rows.append({"entry_id": eid, "word": word, "pos": pos, "english": english,
                         "meanings": [(m.split(" = ") + ["", ""])[:3] for m in meanings.split("|") if m]})
    return rows


def _plain(word):
    """Vowels without tone marks; the caron of š stays."""
    return "".join(c for c in unicodedata.normalize("NFD", word) if c == "\u030c" or not unicodedata.combining(c))


def _senses(row):
    out = []
    for i, (meaning, sesotho, english) in enumerate(row["meanings"], start=1):
        sense = {"sense_id": f"{row['entry_id']}.reader_{i}", "definition_en": meaning,
                 "sesotho_term": [row["word"]], "gloss_source": CITATION}
        if english:
            sense["example"] = english
        if sesotho:
            sense["example_sesotho"] = sesotho
        out.append(sense)
    return out


def _new_entry(row):
    stem = row["word"][3:] if row["word"].startswith("ho ") else row["word"]
    return {
        "entry_id": row["entry_id"], "headword_english": row["english"],
        "pos": [{"tag": row["pos"], "full": row["pos"].capitalize()}],
        "headword_sesotho": [{"orthographic": row["word"]}], "syllables": [row["word"]],
        "morphology": {"root": stem, "derivation": "Given by a Sesotho reader",
                       "noun_class": "15" if row["pos"] == "verb" else "unknown"},
        "senses": _senses(row),
        "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []},
    }


def apply(lexicon, rows):
    """Change the lexicon in place; return the IDs that changed."""
    before = {e["entry_id"]: json.dumps(e, ensure_ascii=False) for e in lexicon}
    by_id = {e["entry_id"]: e for e in lexicon}
    renamed = {}
    for row in rows:
        e = by_id.get(row["entry_id"])
        if e is None:
            if not row["entry_id"].startswith("st_RDR_"):
                raise KeyError(f"{row['entry_id']} is not in the lexicon")
            lexicon.append(_new_entry(row))
            continue
        head = e["headword_sesotho"][0]
        if _plain(head["orthographic"]) != _plain(row["word"]):
            raise ValueError(f"{row['entry_id']} is not {row['word']}")
        head["orthographic"] = row["word"]
        if e["pos"][0]["tag"] != row["pos"]:
            e["pos"] = [{"tag": row["pos"], "full": row["pos"].capitalize()}]
            if row["pos"] == "verb":
                e["morphology"]["noun_class"] = "unknown"
        if row["english"] and e["headword_english"] != row["english"]:
            renamed[e["headword_english"].lower()] = row["english"].lower()
            e["headword_english"] = row["english"]
        e["senses"] = _senses(row) + [s for s in e["senses"] if s.get("gloss_source") != CITATION]
    interest, beget = NOT_SYNONYMS
    for e in lexicon:
        syn = e.get("thesaurus", {}).get("synonyms_en", [])
        new = [renamed.get(s.lower(), s) for s in syn]
        head = e.get("headword_english", "").lower()
        if head in beget:
            new = [s for s in new if s.lower() != interest]
        elif head == interest:
            new = [s for s in new if s.lower() not in beget]
        if new != syn:
            e["thesaurus"]["synonyms_en"] = list(dict.fromkeys(new))
    return [e["entry_id"] for e in lexicon if before.get(e["entry_id"]) != json.dumps(e, ensure_ascii=False)]


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    path = ROOT / "data/lexicon.json"
    lexicon = json.loads(path.read_text(encoding="utf-8"))
    changed = apply(lexicon, load_decisions())
    print(f"Entries changed or added: {len(changed)}")
    if changed and not a.dry_run:
        path.write_text(json.dumps(lexicon, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
