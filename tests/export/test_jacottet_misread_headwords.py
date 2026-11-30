import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_jacottet_misread_headwords as fm  # noqa: E402


def entry(eid, st, defn, nc):
    return {"entry_id": eid, "pos": [{"tag": "noun", "full": "Noun"}],
            "headword_sesotho": [{"orthographic": st}], "syllables": [st],
            "morphology": {"root": st, "noun_class": nc},
            "senses": [{"sense_id": f"{eid}_s1", "definition_en": defn, "sesotho_term": [st]}]}


class MisreadHeadwordTests(unittest.TestCase):
    def test_fixes_headword_gloss_and_class_once(self):
        lex = [entry("st_JAC_326619a5", "lott", "malot?, mountain", "3"),
               entry("st_JAC_e87eafcc", "lekese", "makese, for., case, box", "2"),
               entry("st_JAC_d3c80aea", "hnmpe", "adv., badly", "unknown")]
        changes = fm.apply(lex)
        self.assertEqual(len(changes), 3)
        loti, lekese, hampe = lex
        self.assertEqual(loti["headword_sesotho"][0]["orthographic"], "loti")
        self.assertEqual(loti["morphology"]["root"], "loti")
        self.assertEqual(loti["senses"][0]["definition_en"], "maloti, mountain")
        self.assertEqual(lekese["morphology"]["noun_class"], "3")
        self.assertEqual(hampe["senses"][0]["definition_en"], "adv., badly")  # gloss kept
        self.assertIn("p.200", hampe["senses"][0]["gloss_source"])
        self.assertEqual(fm.apply(lex), [])

    def test_committed_lexicon_is_corrected(self):
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        self.assertEqual(fm.apply(lex), [])
        headwords = {e["headword_sesotho"][0]["orthographic"] for e in lex if e["entry_id"].startswith("st_JAC_")}
        for misread, *_ in fm.FIX.values():
            if misread not in {h for _, h, *_ in fm.FIX.values()}:
                self.assertNotIn(misread, headwords)


if __name__ == "__main__":
    unittest.main()
