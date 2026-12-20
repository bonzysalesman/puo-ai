import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
sys.path.insert(0, str(ROOT / "pipeline" / "export"))
import apply_reader_decisions as rd  # noqa: E402
from build_source_records import build_records  # noqa: E402


def _draft(word="rua"):
    return {"entry_id": "st_LEV20_02", "headword_english": "Inherit / Possess",
            "pos": [{"tag": "noun", "full": "Noun"}], "headword_sesotho": [{"orthographic": word}],
            "morphology": {"root": word, "noun_class": "9"},
            "senses": [{"sense_id": "st_LEV20_02.prop_01", "definition_en": "To take ownership."}],
            "thesaurus": {"synonyms_en": []}}


ROW = {"entry_id": "st_LEV20_02", "word": "rua", "pos": "verb", "english": "",
       "meanings": [("to inherit", ""), ("to raise animals", "ho rua liphoofolo")]}


class ReaderDecisionTests(unittest.TestCase):
    def test_sets_pos_and_adds_cited_meanings(self):
        lex = [_draft()]
        self.assertEqual(rd.apply(lex, [ROW]), ["st_LEV20_02"])
        e = lex[0]
        self.assertEqual((e["pos"][0]["tag"], e["morphology"]["noun_class"]), ("verb", "unknown"))
        self.assertEqual([s["definition_en"] for s in e["senses"]],
                         ["to inherit", "to raise animals", "To take ownership."])
        self.assertEqual(e["senses"][1]["example"], "ho rua liphoofolo")
        self.assertEqual(rd.apply(lex, [ROW]), [])

    def test_reader_and_model_meanings_have_separate_records(self):
        lex = [_draft()]
        rd.apply(lex, [ROW])
        self.assertEqual([(r["source_id"], r["read_methods"]) for r in build_records(lex)],
                         [("sesotho_reader", ["reader_judgement"]), ("gemini_conversation", ["unrecorded"])])

    def test_refuses_another_word_or_unknown_id(self):
        with self.assertRaises(ValueError):
            rd.apply([_draft("ruta")], [ROW])
        with self.assertRaises(KeyError):
            rd.apply([], [ROW])

    def test_committed_lexicon_follows_the_decisions(self):
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        self.assertEqual(rd.apply(lex, rd.load_decisions()), [])

    def test_words_no_dictionary_prints_are_attested_by_the_reader(self):
        entries = json.loads((ROOT / "data/lexical_entries.json").read_text(encoding="utf-8"))
        for word in ("khopo", "tsoala", "qelo"):
            e, = [x for x in entries if x["lemma"] == word and x["pos"] == "noun"]
            self.assertEqual(e["status"], "attested")
            self.assertIn("sesotho_reader", e["source_ids"])

    def test_no_part_of_speech_conflict_is_left(self):
        queue = json.loads((ROOT / "data/review_queue.json").read_text(encoding="utf-8"))
        self.assertEqual([q["entry_id"] for q in queue if q["reason"] == "draft_pos_differs"], [])

    def test_tone_marks_from_the_reader(self):
        lex = [_draft("khopo")]
        rd.apply(lex, [dict(ROW, word="khōpō")])
        self.assertEqual(lex[0]["headword_sesotho"][0]["orthographic"], "khōpō")
        with self.assertRaises(ValueError):
            rd.apply([_draft("tsaba")], [dict(ROW, word="tšaba")])

    def test_boil_the_sore(self):
        # Casalis prints "Boil, n. lethōpa"; the old import had "sethupha".
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        boil, = [e for e in lex if e["entry_id"] == "st_CAS_B_4b995f718c"]
        self.assertIn("(a sore) lethōpa", boil["senses"][0]["definition_en"])
        self.assertNotIn("sethupha", json.dumps(lex, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
