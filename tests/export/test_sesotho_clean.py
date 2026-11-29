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

    def test_digit_misreads_restore_french_letterforms(self):
        self.assertEqual(clean_sesotho("bohl6k6"), "bohlôkô")
        self.assertEqual(clean_sesotho("t§im6"), "tšimô")
        self.assertEqual(clean_sesotho("t§6ana"), "tšôana")
        self.assertEqual(clean_sesotho("lét¥6l0"), "létšôlo")
        self.assertEqual(clean_sesotho("m6s0"), "môso")
        self.assertEqual(clean_sesotho("1é"), "lé")
        self.assertEqual(clean_sesotho("e ntle haho-16"), "e ntle haho-lô")
        self.assertEqual(clean_sesotho("mahôô-h66"), "mahôô-hôô")
        self.assertEqual(clean_sesotho("khohlo e t3esane"), "khohlo e tšesane")
        self.assertEqual(clean_sesotho("1 setšelo"), "setšelo")
        self.assertEqual(clean_sesotho("e tlang e seng ka nako. 1"), "e tlang e seng ka nako")

    def test_real_numbers_and_ambiguous_digits_are_kept(self):
        for value in ("tekanyo ea bolelele ( yarede tse 1760 )", "chelete e etsang 2/",
                      "Bo (1)", "6 gorofo", "ho 216", "e 1 tang ho loana"):
            self.assertEqual(clean_sesotho(value), value)
        self.assertEqual(review_flags("6 gorofo"), ["digit"])

    def test_uncertain_noise_is_flagged_not_changed(self):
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
