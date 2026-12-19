"""Phase 2: English-headed entries are read out as English-Sesotho equivalents."""

import json
import unittest
from pathlib import Path

from build_equivalents import build, classify, looks_english, parse_items, parse_translations, split_at_stops, split_label
from build_source_records import model_sense_ids

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover
    Draft202012Validator = None

ROOT = Path(__file__).resolve().parents[2]


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class CommittedEquivalentsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lexicon = _load("data/lexicon.json")
        cls.records = _load("data/source_records.json")
        cls.equivalents = _load("data/equivalents.json")
        cls.review = _load("data/equivalents.review.json")

    @unittest.skipIf(Draft202012Validator is None, "jsonschema is not installed")
    def test_schema(self):
        errors = list(Draft202012Validator(_load("schemas/equivalents.schema.json")).iter_errors(self.equivalents))
        self.assertEqual(errors, [], [e.message for e in errors[:5]])

    def test_committed_files_are_current(self):
        eq, rv = build(self.lexicon, self.records)
        self.assertEqual(self.equivalents, eq, "equivalents.json is stale; run `make source-records`")
        self.assertEqual(self.review, rv, "equivalents.review.json is stale; run `make source-records`")

    def test_ids_unique_and_references_resolve(self):
        ids = [e["equivalent_id"] for e in self.equivalents]
        self.assertEqual(len(ids), len(set(ids)))
        senses = {s["sense_id"] for e in self.lexicon for s in e["senses"]}
        recs = {r["record_id"] for r in self.records}
        bad = [e["equivalent_id"] for e in self.equivalents
               if e["sense_id"] not in senses or e["record_id"] not in recs]
        self.assertEqual(bad, [])

    def test_every_english_headed_sense_is_accounted_for(self):
        covered = {e["sense_id"] for e in self.equivalents if "flags" not in e}
        covered |= {r["sense_id"] for r in self.review}
        entries = {e["entry_id"]: e for e in self.lexicon}
        missing = [
            s["sense_id"]
            for r in self.records
            if r["status"] == "current" and r["direction"] == "en_to_st" and "__" not in r["record_id"]
            for s in entries[r["entry_id"]]["senses"]
            if s["sense_id"] not in covered
        ]
        self.assertEqual(missing, [], f"{len(missing)} English-headed senses with no equivalent or review row")


    def test_no_label_is_left_in_the_sesotho(self):
        bad = [(e["en_terms"], e["st_text"]) for e in self.equivalents if split_label(e["st_text"])[0]]
        self.assertEqual(bad, [], f"{len(bad)} equivalents start with a label, e.g. {bad[:5]}")

    def test_model_senses_are_credited_to_the_model(self):
        model = {s for e in self.lexicon for s in model_sense_ids(e)}
        sources = {e["source_id"] for e in self.equivalents if e["sense_id"] in model}
        self.assertEqual(sources, {"gemini_conversation"})


class ParsingTests(unittest.TestCase):
    def test_printed_stops_end_an_item(self):
        self.assertEqual(split_at_stops("lehalapa. lebaleba."), "lehalapa, lebaleba.")
        self.assertEqual(split_at_stops("khale hahōlō. v. ho lakatsa."), "khale hahōlō; v. ho lakatsa.")
        self.assertEqual(parse_translations(split_at_stops("(a result) qetello. phetho.")),
                         [("a result", "qetello"), ("a result", "phetho")])
        for text in ("ho lèlala; n. (act of looking) chalimo.", "rèna holim'a... ka matla.",
                     "letšèho (plur. litšeho).", "ea rōna, etc. tsa rōna."):
            self.assertEqual(split_at_stops(text), text)

    def test_stops_split_only_reread_casalis_text(self):
        def texts(citation):
            sense = {"sense_id": "x.s1", "definition_en": "lehalapa. lebaleba.", "sesotho_term": ["lehalapa"]}
            if citation:
                sense["gloss_source"] = citation
            entry = {"entry_id": "x", "headword_english": "Palate", "senses": [sense],
                     "headword_sesotho": [{"orthographic": "lehalapa"}]}
            record = {"record_id": "rec_x", "entry_id": "x", "source_id": "casalis_esv",
                      "status": "current", "direction": "en_to_st"}
            return [e["st_text"] for e in build([entry], [record])[0]]
        self.assertEqual(texts("Casalis, read from the page image, PDF p.177"), ["lehalapa", "lebaleba"])
        self.assertEqual(texts(None), ["lehalapa. lebaleba"])
        self.assertEqual(texts("Mabille, re-read from the page image, PDF p.54"), ["lehalapa. lebaleba"])

    def test_labels_are_taken_off(self):
        self.assertEqual(parse_items("sehato, motsamao; v. ho hata, tsamaéa."),
                         [(None, None, "sehato"), (None, None, "motsamao"),
                          (None, "v.", "ho hata"), (None, None, "tsamaéa")])
        self.assertEqual(parse_items("phahlo; v. (to tie up) ho phutha; khōmō, plur. likhōmō"),
                         [(None, None, "phahlo"), ("to tie up", "v.", "ho phutha"),
                          (None, None, "khōmō"), (None, "plur.", "likhōmō")])
        self.assertEqual(split_label("v ho tea"), ("v.", "ho tea"))
        self.assertEqual(split_label("V. ho thusa"), ("v.", "ho thusa"))
        for word in ("ntho", "ntlō ea", "vene", "plata", "na"):
            self.assertEqual(split_label(word), (None, word))

    def test_contexts_and_lists(self):
        self.assertEqual(
            parse_translations("(usual) ea mehla, ea bohle ; (plain) e sa tsotehang."),
            [("usual", "ea mehla"), ("usual", "ea bohle"), ("plain", "e sa tsotehang")],
        )

    def test_commas_inside_brackets_stay_together(self):
        self.assertEqual(parse_translations("bolaoli (bo loketseng, bo hlokahalang)"),
                         [(None, "bolaoli (bo loketseng, bo hlokahalang)")])

    def test_colon_context(self):
        self.assertEqual(parse_translations("to be dissatisfied: ho belaela"),
                         [("to be dissatisfied", "ho belaela")])

    def test_kinds_and_stem_hint(self):
        self.assertEqual(classify("ho rata"), ("infinitive", "-rata"))
        self.assertEqual(classify("ho etsa hampe"), ("infinitive_phrase", None))
        self.assertEqual(classify("e utloang"), ("relative", None))
        self.assertEqual(classify("lelimo"), ("word", None))
        self.assertEqual(classify("likoloi tsa ntoa"), ("phrase", None))

    def test_english_detection(self):
        self.assertTrue(looks_english("to lay aside"))
        self.assertTrue(looks_english("the full moon"))
        self.assertFalse(looks_english("phatša"))
        self.assertFalse(looks_english("mahareng a"))
        self.assertFalse(looks_english("mali a bona a holim 'a bona"))


if __name__ == "__main__":
    unittest.main()
