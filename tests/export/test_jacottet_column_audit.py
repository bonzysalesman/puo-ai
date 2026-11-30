import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_jacottet_column_audit as fa  # noqa: E402


def entry(eid, st, defn):
    return {"entry_id": eid, "headword_english": "", "pos": [{"tag": "noun", "full": "Noun"}],
            "headword_sesotho": [{"orthographic": st}], "syllables": [st],
            "morphology": {"root": st, "noun_class": "unknown"},
            "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []},
            "senses": [{"sense_id": f"{eid}_s1", "definition_en": defn, "sesotho_term": [st]}]}


class ColumnAuditApplyTests(unittest.TestCase):
    def run_apply(self):
        lex = [entry("st_JAC_f8dc0b53", "bohlale", ", wisdom,"),
               entry("st_JAC_44d7bd74", "ning", "; adj., wise, cunning"),
               entry("st_JAC_9bae1896", "mantsoe", ", voice,"),
               entry("st_JAC_d626196a", "habonolo", ", adv., softly")]
        removed = [dict(entry("st_JAC_b3f648b4", "ka", "adv., always"),
                        removed_reason="jacottet_fragment_never_injected")]
        att = [{"attestation_id": "a1", "sense_id": "st_JAC_44d7bd74_s1"},
               {"attestation_id": "a2", "sense_id": "st_JAC_f8dc0b53_s1"}]
        return fa.apply(lex, removed, att), att

    def test_fixes_restores_adds_and_drops(self):
        (lex, removed, newly, notes, n_restored, n_added), att = self.run_apply()
        by_id = {e["entry_id"]: e for e in lex}
        self.assertEqual(by_id["st_JAC_f8dc0b53"]["senses"][0]["definition_en"],
                         "wisdom, cunning; adj., wise, cunning")
        self.assertEqual(by_id["st_JAC_9bae1896"]["headword_sesotho"][0]["orthographic"], "lentsoe")
        self.assertEqual(by_id["st_JAC_9bae1896"]["morphology"]["noun_class"], "3")
        self.assertEqual(by_id["st_JAC_d626196a"]["senses"][0]["definition_en"], "adv., softly")
        self.assertEqual(by_id["st_JAC_b3f648b4"]["headword_sesotho"][0]["orthographic"], "ka mehla")
        self.assertEqual(by_id["st_JAC_b3f648b4"]["pos"][0]["tag"], "adverb")
        self.assertEqual((n_restored, n_added), (1, len(fa.NEW)))
        self.assertEqual(removed, [])
        self.assertEqual([(e["entry_id"], e["removed_reason"]) for e in newly],
                         [("st_JAC_44d7bd74", "jacottet_split_line_consumed")])
        self.assertNotIn("st_JAC_44d7bd74", by_id)
        self.assertEqual([a["attestation_id"] for a in att], ["a2"])  # the fragment's match is deleted
        muso = by_id[fa.new_id("'muso", 207)]
        self.assertEqual(muso["senses"][0]["definition_en"], "mebuso, government")

    def test_safe_to_rerun(self):
        (lex, removed, newly, *_), _ = self.run_apply()
        again = fa.apply([json.loads(json.dumps(e)) for e in lex], removed + newly, [])
        self.assertEqual(again[0], lex)
        self.assertEqual(again[2], [])


class ColumnAuditDataTests(unittest.TestCase):
    def test_committed_data_is_repaired(self):
        lex = {e["entry_id"]: e for e in json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))}
        removed = {e["entry_id"] for e in json.loads((ROOT / "data/lexicon.removed.json").read_text(encoding="utf-8"))}
        self.assertEqual(set(fa.DROP) & set(lex), set())
        self.assertEqual(set(fa.DROP) - removed, set())
        self.assertEqual(set(fa.RESTORE) - set(lex), set())
        self.assertEqual(set(fa.RESTORE) & removed, set())
        for headword, _, _, _, page in fa.NEW:
            self.assertIn(fa.new_id(headword, page), lex, headword)
        for eid, (headword, gloss, *_rest) in fa.FIX.items():
            e = lex[eid]
            if headword:
                self.assertEqual(e["headword_sesotho"][0]["orthographic"], headword)
            self.assertIn(gloss, [s["definition_en"] for s in e["senses"]])
        attested = {a["sense_id"] for a in json.loads((ROOT / "data/attestations.json").read_text(encoding="utf-8"))}
        live = {s["sense_id"] for e in lex.values() for s in e["senses"]}
        self.assertEqual({s for s in attested if s.startswith("st_JAC_")} - live, set())


if __name__ == "__main__":
    unittest.main()
