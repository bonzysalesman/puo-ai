import json
import tempfile
import unittest
from pathlib import Path

from delete_junk_entries import classify, delete_junk
from inject_historical_entries import inject_staged_entries_split

ENGLISH = {"illness", "causative", "away"}


def entry(eid, st, defs, en=""):
    return {
        "entry_id": eid, "headword_english": en, "pos": [],
        "headword_sesotho": [{"orthographic": st, "tone_marked": "", "ipa": "", "tone_pattern": ""}],
        "senses": [{"sense_id": f"{eid}.{i}", "definition_en": d, "sesotho_term": [st]}
                   for i, d in enumerate(defs)],
    }


class ClassifyTests(unittest.TestCase):
    def verdict(self, st, defs, en=""):
        return classify(entry("x", st, defs, en), ENGLISH)

    def test_placeholders_and_page_markers(self):
        self.assertEqual(self.verdict("MABILLE_page_021_left_A", ["anything"]), ("junk", "placeholder"))
        self.assertEqual(self.verdict("OTHER", ["placeholder for further content"]), ("junk", "placeholder"))

    def test_no_letters(self):
        self.assertEqual(self.verdict("8-10", ["8-10"]), ("junk", "no_letters"))

    def test_misparses(self):
        self.assertEqual(self.verdict("ho (", [""]), ("junk", "misparse_no_headword"))
        self.assertEqual(self.verdict("ho 216", [""]), ("junk", "misparse_no_headword"))
        self.assertEqual(self.verdict("illness", [";"]), ("junk", "misparse_english_in_sesotho_slot"))
        self.assertEqual(self.verdict("Causative", ["24: 5-6"]), ("junk", "misparse_english_in_sesotho_slot"))

    def test_real_word_with_lost_gloss_is_kept_for_review(self):
        self.assertEqual(self.verdict("lentsoe", ["(3)"]), ("review", "definition_lost"))

    def test_normal_and_garbled_headword_entries_are_kept(self):
        self.assertEqual(self.verdict("ntja", ["dog"], "Dog"), (None, None))
        self.assertEqual(self.verdict("6", ["6, pron., he, she"]), (None, None))


class DeleteJunkTests(unittest.TestCase):
    def test_removes_junk_and_quarantines_its_attestations(self):
        lex = [entry("a", "ntja", ["dog"], "Dog"), entry("b", "34", ["34: 3-4"])]
        atts = [{"attestation_id": "1", "sense_id": "a.0", "corpus_id": "c"},
                {"attestation_id": "2", "sense_id": "b.0", "corpus_id": "c"}]
        kept, removed, atts_out, quarantined, review = delete_junk(lex, atts, ENGLISH)
        self.assertEqual([e["entry_id"] for e in kept], ["a"])
        self.assertEqual(removed[0]["removed_reason"], "no_letters")
        self.assertEqual([a["attestation_id"] for a in atts_out], ["1"])
        self.assertEqual(quarantined[0]["quarantine_reason"], "sense_removed_as_junk")

    def test_inject_skips_junk(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            for name in ("lexicon", "corpus", "attestations"):
                (tmp / f"{name}.json").write_text("[]", encoding="utf-8")
            staged = [
                {"headword_english": ["Away"], "pos": ["adverb"],
                 "headword_sesotho": {"orthographic": "hole"}, "senses": [{"definition": "hole"}]},
                {"headword_english": ["Parsed historical definition."], "pos": [],
                 "headword_sesotho": {"orthographic": "MABILLE_page_021_left_A"},
                 "senses": [{"definition": "Parsed historical definition."}]},
            ]
            (tmp / "staged.json").write_text(json.dumps(staged), encoding="utf-8")
            inject_staged_entries_split(str(tmp / "lexicon.json"), str(tmp / "corpus.json"),
                                        str(tmp / "attestations.json"), [str(tmp / "staged.json")])
            lexicon = json.loads((tmp / "lexicon.json").read_text(encoding="utf-8"))
            self.assertEqual([e["headword_english"] for e in lexicon], ["Away"])


if __name__ == "__main__":
    unittest.main()
