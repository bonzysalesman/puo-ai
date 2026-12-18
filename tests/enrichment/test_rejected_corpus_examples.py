"""The corpus example passes must skip entries a reviewer ruled out."""
import copy
import json
import unittest

from pipeline.enrichment import add_corpus_examples as phrase
from pipeline.enrichment import add_corpus_examples_by_gloss as gloss

ENTRY = {"entry_id": "x1", "headword_sesotho": [{"orthographic": "chelete"}],
         "senses": [{"sense_id": "x1.sense_1", "definition_en": "bank money", "sesotho_term": ["chelete"]}]}
ROW = {"corpus_id": "c1", "sesotho_text": "Ke ea banka ho ntša chelete.",
       "english_text": "I am going to the bank to withdraw money."}
# filler rows keep "money" below the by-gloss pass's common-word limit
CORPUS = [ROW] + [{"corpus_id": f"f{i}", "sesotho_text": "letho", "english_text": "nothing here"} for i in range(40)]


class RejectedCorpusExamplesTests(unittest.TestCase):
    def test_both_passes_skip_rejected_entries(self):
        for module in (phrase, gloss):
            with self.subTest(module.__name__):
                lexicon = [copy.deepcopy(ENTRY)]
                self.assertEqual(module.attach_examples(lexicon, CORPUS, rejected={"x1"})[0], 0)
                self.assertNotIn("example", lexicon[0]["senses"][0])
                self.assertEqual(module.attach_examples(lexicon, CORPUS)[0], 1)

    def test_rejected_entries_have_no_corpus_example(self):
        rejected = phrase.load_rejected()
        with open("data/lexicon.json", encoding="utf-8") as f:
            lexicon = {e["entry_id"]: e for e in json.load(f)}
        self.assertIn("st_CAS_P158_46960a47", rejected)  # Much
        self.assertEqual([i for i in rejected if i in lexicon
                          and any(s.get("example_sesotho") for s in lexicon[i]["senses"])], [])


if __name__ == "__main__":
    unittest.main()
