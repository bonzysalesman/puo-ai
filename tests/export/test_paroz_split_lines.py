import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_paroz_split_lines as ps  # noqa: E402


def entry(eid, st, defn):
    return {"entry_id": eid, "headword_english": "", "pos": [{"tag": "noun", "full": "Noun"}],
            "headword_sesotho": [{"orthographic": st}], "morphology": {"noun_class": "unknown"},
            "senses": [{"sense_id": f"{eid}_s1", "definition_en": defn, "sesotho_term": [st]}]}


class ParozSplitLineTests(unittest.TestCase):
    def test_appends_wrap_fixes_pos_and_records_fragments(self):
        lex = [entry("st_PAR_d0cdc535", "chésa", "to burn (something), to be hot [from hé cha,")]
        staged = {"st_PAR_77ee17b9": {"entry_id": "st_PAR_77ee17b9"},
                  "st_PAR_5be0ca00": {"entry_id": "st_PAR_5be0ca00"}}
        out, removed, _ = ps.apply(lex, [], staged)
        chesa = out[0]
        self.assertEqual(chesa["senses"][0]["definition_en"], "to burn (something), to be hot [from hé cha, to burn]")
        self.assertEqual([p["tag"] for p in chesa["pos"]], ["verb"])
        self.assertEqual({e["entry_id"]: e["removed_reason"] for e in removed},
                         {"st_PAR_77ee17b9": "paroz_split_line_consumed",
                          "st_PAR_5be0ca00": "paroz_index_or_fragment_never_injected"})
        self.assertIn("st_PAR_d5290fc0", {e["entry_id"] for e in out})

    def test_rerun_does_not_append_twice(self):
        lex = [entry("st_PAR_d0cdc535", "chésa", "to be hot [from hé cha,")]
        once, _, _ = ps.apply(lex, [], {})
        twice, _, _ = ps.apply(once, [], {})
        self.assertEqual(twice[0]["senses"][0]["definition_en"], "to be hot [from hé cha, to burn]")
        self.assertEqual(len(twice), len(once))

    def test_committed_lexicon(self):
        by_id = {e["entry_id"]: e for e in json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))}
        own = lambda eid: not ps._reread(by_id[eid]["senses"][0])  # noqa: E731  image re-reads win
        for eid, (text, *_rest) in ps.APPEND.items():
            self.assertTrue(not own(eid) or by_id[eid]["senses"][0]["definition_en"].endswith(text), eid)
        for eid, (headword, gloss, *_rest) in ps.NEW.items():
            if own(eid):
                self.assertEqual(by_id[eid]["senses"][0]["definition_en"], gloss)


if __name__ == "__main__":
    unittest.main()
