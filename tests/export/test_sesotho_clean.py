import unittest

from sesotho_clean import clean_sesotho, review_flags
from split_datasets import split_datasets


class CleanSesothoTests(unittest.TestCase):
    def test_strips_edge_punctuation(self):
        self.assertEqual(clean_sesotho("poone."), "poone")
        self.assertEqual(clean_sesotho("mohedene. "), "mohedene")
        self.assertEqual(clean_sesotho(".e otileng"), "e otileng")
        self.assertEqual(clean_sesotho("ho tla;"), "ho tla")

    def test_keeps_orthographic_apostrophe_and_diacritics(self):
        self.assertEqual(clean_sesotho("'mutla."), "'mutla")
        self.assertEqual(clean_sesotho("’mala o botëo."), "’mala o botëo")
        self.assertEqual(clean_sesotho("khômô"), "khômô")

    def test_fixes_s_caron_misreads(self):
        self.assertEqual(clean_sesotho("tSimo"), "tšimo")
        self.assertEqual(clean_sesotho("e t8ehali."), "e tšehali")
        self.assertEqual(clean_sesotho("Tsela"), "Tsela")  # real word untouched

    def test_collapses_spaces_and_is_idempotent(self):
        once = clean_sesotho("adj.  e t8esane.")
        self.assertEqual(once, "adj. e tšesane")
        self.assertEqual(clean_sesotho(once), once)

    def test_uncertain_noise_is_flagged_not_changed(self):
        self.assertEqual(clean_sesotho("bohl6k6"), "bohl6k6")
        self.assertEqual(review_flags("bohl6k6"), ["digit"])
        self.assertIn("capital_inside_word", review_flags("tbathO"))
        self.assertIn("unbalanced_parenthesis", review_flags("mesili)"))
        self.assertEqual(review_flags("ho thibela (stop)"), [])
        self.assertEqual(review_flags("setopo / litopo"), [])

    def test_split_datasets_cleans_staged_entries(self):
        lexicon, _, _ = split_datasets([{
            "headword_english": "Maize", "pos": ["n."],
            "headword_sesotho": {"orthographic": "poone."},
            "senses": [{"definition": "poone.", "sesotho_term": ["poone.", "poone", "tSimo"]}],
        }])
        entry = lexicon[0]
        self.assertEqual(entry["headword_sesotho"][0]["orthographic"], "poone")
        self.assertEqual(entry["senses"][0]["sesotho_term"], ["poone", "tšimo"])


if __name__ == "__main__":
    unittest.main()
