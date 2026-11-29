import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipeline" / "historical"))
from fix_jacottet_lost_glosses import FIXES, apply_fixes  # noqa: E402


def entry(eid, st, defn):
    return {"entry_id": eid, "headword_english": "", "pos": [], "syllables": [st],
            "headword_sesotho": [{"orthographic": st}], "morphology": {"noun_class": "unknown"},
            "senses": [{"sense_id": f"{eid}.s1", "definition_en": defn, "sesotho_term": [st]}]}


class JacottetGlossTests(unittest.TestCase):
    def test_restores_gloss_and_consumes_fragment(self):
        lex = [entry("st_JAC_bed37609", "lentsoe", "(3)"), entry("st_JAC_frag", "wor", "d"),
               entry("st_JAC_other", "wor", "d")]
        kept, removed, fixed, _ = apply_fixes(lex, [])
        self.assertEqual(fixed, ["st_JAC_bed37609"])
        self.assertEqual(kept[0]["senses"][0]["definition_en"], "word")
        self.assertEqual(kept[0]["morphology"]["noun_class"], "3")
        self.assertEqual([e["entry_id"] for e in removed], ["st_JAC_frag"])  # only one consumed

    def test_attested_fragment_is_not_removed(self):
        lex = [entry("st_JAC_bed37609", "lentsoe", "(3)"), entry("st_JAC_frag", "wor", "d")]
        atts = [{"attestation_id": "a", "sense_id": "st_JAC_frag.s1", "corpus_id": "c"}]
        _, removed, _, notes = apply_fixes(lex, atts)
        self.assertEqual(removed, [])
        self.assertTrue(any("fragment 'wor' not found" in n for n in notes))

    def test_headword_correction_updates_terms_and_syllables(self):
        kept, _, _, _ = apply_fixes([entry("st_JAC_4af18b2a", "mokotatste", "(2)")], [])
        e = kept[0]
        self.assertEqual(e["headword_sesotho"][0]["orthographic"], "mokotatsie")
        self.assertEqual(e["syllables"], ["mokotatsie"])
        self.assertEqual(e["senses"][0]["sesotho_term"], ["mokotatsie"])

    def test_committed_lexicon_has_the_restored_glosses(self):
        path = Path(__file__).resolve().parents[2] / "data" / "lexicon.json"
        by_id = {e["entry_id"]: e for e in json.loads(path.read_text(encoding="utf-8"))}
        for eid, (gloss, *_rest) in FIXES.items():
            self.assertEqual(by_id[eid]["senses"][0]["definition_en"], gloss)


if __name__ == "__main__":
    unittest.main()
