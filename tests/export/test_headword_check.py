import json
import tempfile
import unittest
from pathlib import Path

from headword_check import HeadwordChecker, unknown_tokens
from inject_historical_entries import inject_staged_entries_split

WORDS = {"afternoon", "agitate", "away", "haven", "heaven", "gratuity", "half", "moon"}


def _staged(headword, st):
    return {
        "headword_english": [headword], "pos": ["noun"],
        "headword_sesotho": {"orthographic": st},
        "senses": [{"definition": st}],
    }


class HeadwordCheckTests(unittest.TestCase):
    def test_real_words_and_inflections_pass(self):
        self.assertEqual(unknown_tokens("Haven", WORDS), [])
        self.assertEqual(unknown_tokens("Afternoons", WORDS), [])
        self.assertEqual(unknown_tokens("Agitated", WORDS), [])
        self.assertEqual(unknown_tokens("Half-moon", WORDS), [])

    def test_ocr_garble_is_flagged_with_suggestions(self):
        checker = HeadwordChecker(WORDS, ["afternoon"])
        finding = checker.check("aflernoon")
        self.assertEqual(finding["unknown_words"], ["aflernoon"])
        self.assertIn("afternoon", finding["suggested_english"]["aflernoon"])
        self.assertIn("afternoon", finding["similar_lexicon_headwords"])
        self.assertEqual(checker.check("hnlf-moon")["suggested_english"]["hnlf"], ["half"])

    def test_close_real_word_is_not_flagged(self):
        # Similar to an existing headword, but a real word: must not be held.
        self.assertIsNone(HeadwordChecker(WORDS, ["heaven"]).check("haven"))


class InjectHeadwordCheckTests(unittest.TestCase):
    def _run(self, mode, existing=()):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        tmp = Path(td.name)
        (tmp / "lexicon.json").write_text(json.dumps(list(existing)), encoding="utf-8")
        (tmp / "corpus.json").write_text("[]", encoding="utf-8")
        (tmp / "attestations.json").write_text("[]", encoding="utf-8")
        staged = [_staged("Away", "hole"), _staged("Grratuity", "moputso")]
        (tmp / "staged.json").write_text(json.dumps(staged), encoding="utf-8")
        inject_staged_entries_split(
            lexicon_file=str(tmp / "lexicon.json"),
            corpus_file=str(tmp / "corpus.json"),
            attestations_file=str(tmp / "attestations.json"),
            staged_files=[str(tmp / "staged.json")],
            headword_check=mode,
            wordlist=WORDS if mode != "off" else None,
            review_file=str(tmp / "review.json"),
        )
        lexicon = json.loads((tmp / "lexicon.json").read_text(encoding="utf-8"))
        review_path = tmp / "review.json"
        review = json.loads(review_path.read_text(encoding="utf-8")) if review_path.exists() else []
        return [e["headword_english"] for e in lexicon], review

    def test_hold_leaves_suspect_out_and_writes_review(self):
        heads, review = self._run("hold")
        self.assertEqual(heads, ["Away"])
        self.assertEqual(len(review), 1)
        self.assertEqual(review[0]["headword_english"], "Grratuity")
        self.assertEqual(review[0]["action"], "held")
        self.assertIn("gratuity", review[0]["suggested_english"]["grratuity"])
        self.assertIn("senses", review[0]["entry"])  # enough to re-stage after fixing

    def test_warn_injects_but_still_reports(self):
        heads, review = self._run("warn")
        self.assertEqual(heads, ["Away", "Grratuity"])
        self.assertEqual(review[0]["action"], "injected")

    def test_off_is_the_library_default_behaviour(self):
        heads, review = self._run("off")
        self.assertEqual(heads, ["Away", "Grratuity"])
        self.assertEqual(review, [])

    def test_headword_already_in_lexicon_is_not_rechecked(self):
        existing = [{
            "entry_id": "x", "headword_english": "Grratuity",
            "headword_sesotho": [{"orthographic": "other"}], "pos": [],
            "senses": [{"sense_id": "x.s1", "definition_en": "other", "sesotho_term": ["other"]}],
        }]
        heads, review = self._run("hold", existing)
        self.assertEqual(heads, ["Grratuity", "Away", "Grratuity"])
        self.assertEqual(review, [])

    def test_check_without_wordlist_is_an_error(self):
        with self.assertRaises(ValueError):
            inject_staged_entries_split("a", "b", "c", [], headword_check="hold", wordlist=set())


if __name__ == "__main__":
    unittest.main()
