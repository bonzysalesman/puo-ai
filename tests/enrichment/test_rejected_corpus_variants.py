"""The corpus variants pass must skip forms a reviewer ruled out."""
import copy
import json
import unittest

from pipeline.enrichment import add_corpus_variants as variants

ENTRY = {"entry_id": "x1", "headword_sesotho": [{"orthographic": "r\u014dna"}],
         "senses": [{"sense_id": "x1.sense_1", "sesotho_term": ["r\u014dna"]}]}


class RejectedCorpusVariantsTests(unittest.TestCase):
    def test_pass_skips_rejected_forms_of_that_entry_only(self):
        lexicon = [copy.deepcopy(ENTRY), dict(copy.deepcopy(ENTRY), entry_id="x2")]
        self.assertEqual(variants.apply_variants(lexicon, {"rona": "r\u014dna"}, {"x1": {"rona"}})[1], 1)
        self.assertEqual([e["senses"][0]["sesotho_term"] for e in lexicon], [["r\u014dna"], ["r\u014dna", "rona"]])

    def test_rejected_forms_are_not_in_the_lexicon(self):
        rejected = variants.load_rejected()
        with open("data/lexicon.json", encoding="utf-8") as f:
            lexicon = {e["entry_id"]: e for e in json.load(f)}
        self.assertEqual(rejected["st_CAS_P170_904093b7"], {"eea"})  # On!
        for entry_id, forms in rejected.items():
            for s in lexicon[entry_id]["senses"]:
                self.assertFalse(forms & set(s.get("sesotho_term", [])), entry_id)


if __name__ == "__main__":
    unittest.main()
