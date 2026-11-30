import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_paroz_misread_headwords as fm  # noqa: E402


class ParozMisreadHeadwordTests(unittest.TestCase):
    def test_fixes_headword_keeps_pos_and_gloss(self):
        pos = [{"tag": "verb", "full": "Verb (intransitive)", "features": ["intransitive"], "source_tag": "v.i."}]
        e = {"entry_id": "st_PAR_73801855", "pos": pos, "headword_sesotho": [{"orthographic": "héla"}],
             "syllables": ["héla"], "morphology": {"root": "héla"},
             "senses": [{"sense_id": "st_PAR_73801855_s1", "definition_en": "to grow, to get old",
                         "sesotho_term": ["héla"]}]}
        self.assertEqual(fm.apply([e]), [("st_PAR_73801855", "héla", "hôla")])
        self.assertEqual((e["headword_sesotho"][0]["orthographic"], e["morphology"]["root"],
                          e["senses"][0]["sesotho_term"]), ("hôla", "hôla", ["hôla"]))
        self.assertEqual((e["pos"], e["senses"][0]["definition_en"]), (pos, "to grow, to get old"))
        self.assertEqual(fm.apply([e]), [])

    def test_fixes_gloss(self):
        e = {"entry_id": "st_PAR_008f290b", "pos": [], "headword_sesotho": [{"orthographic": "ana"}],
             "syllables": ["ana"], "morphology": {"root": "ana"},
             "senses": [{"sense_id": "st_PAR_008f290b_s1", "definition_en": "to sweat", "sesotho_term": ["ana"]}]}
        self.assertEqual(fm.apply([e]), [("st_PAR_008f290b", "ana", "ana")])
        self.assertEqual(e["senses"][0]["definition_en"], "to swear")
        self.assertEqual(fm.apply([e]), [])

    def test_committed_lexicon_is_corrected(self):
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        self.assertEqual(fm.apply(lex), [])


if __name__ == "__main__":
    unittest.main()
