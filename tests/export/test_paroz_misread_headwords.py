import json
import re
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
        self.assertEqual(fm.apply([e]), [("st_PAR_73801855", "héla", "hōla")])
        self.assertEqual((e["headword_sesotho"][0]["orthographic"], e["morphology"]["root"],
                          e["senses"][0]["sesotho_term"]), ("hōla", "hōla", ["hōla"]))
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
        by_id = {e["entry_id"]: e for e in lex}
        hw = lambda eid: by_id[eid]["headword_sesotho"][0]["orthographic"]  # noqa: E731
        self.assertEqual([hw(eid) for eid in ("st_PAR_ed0b87cb", "st_PAR_060ba5cb", "st_PAR_1fecca9a")],
                         ["bahōlō", "lēfatšē", "mōshēmanē"])
        gloss = lambda eid: by_id[eid]["senses"][0]["definition_en"]  # noqa: E731
        self.assertEqual([gloss(eid) for eid in ("st_PAR_6f0ea476", "st_PAR_f93d6526", "st_PAR_efefa59c")],
                         ["at home", "cl.6, wool", "to be cold"])
        # read in the full pass on the images: headwords both OCR runs agreed on, Sesotho in etymologies
        self.assertEqual([hw(eid) for eid in ("st_PAR_609b2696", "st_PAR_401e1292", "st_PAR_bb2e3101",
                                              "st_PAR_f0a67aad")], ["lēihlò", "Lēkhōŏa", "qhana", "tšèla"])
        self.assertEqual(gloss("st_PAR_8ce2b90d"), "cl.2, debt, guilt, adj., guilty [from hō lata, to fetch]")

    def test_sync_roots(self):
        e = {"entry_id": "st_PAR_x", "headword_sesotho": [{"orthographic": "bontša"}],
             "morphology": {"root": "bont¥a"}, "senses": [{"sense_id": "st_PAR_x_s1"}]}
        merged = {"entry_id": "st_PAR_y", "headword_sesotho": [{"orthographic": "bata"}],
                  "morphology": {"root": "bata,"}, "senses": [{"sense_id": "st_PAR_y_s1"}, {"sense_id": "st_JAC_z_s1"}]}
        self.assertEqual(fm.sync_roots([e, merged]), [("st_PAR_x", "bont¥a", "bontša")])
        self.assertEqual(merged["morphology"]["root"], "bata,")
        self.assertEqual(fm.sync_roots([e]), [])

    def test_committed_roots(self):
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        self.assertEqual(fm.sync_roots(lex), [])

    def test_no_paroz_gloss_is_a_raw_line(self):
        import re
        lab = r"(n\.|v\.|V\.|adv\.|adj\.|conj\.|pron\.|prep\.|interj\.|interr\.|verb\.|tt\.|locat\.)"
        raw = re.compile(r"^(?!cl\.|plur\.|1\.\d)[^\s,(;?]+(?:\s+[^\s,(;?]+)?\s*(\([^)]*\)\s*\.?)?\s*[,.]?\s*" + lab)
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        self.assertEqual([e["entry_id"] for e in lex if e["entry_id"].startswith("st_PAR_")
                          and raw.search(e["senses"][0]["definition_en"])], [])

    def test_every_fix_changes_something(self):
        noop = [eid for eid, (old, new, gloss, _) in fm.FIX.items() if gloss is None and old == new]
        self.assertEqual(noop, [])
        self.assertEqual([new for _, new, _, _ in fm.FIX.values() if re.search("[éôÉÔ]", new)], [])
        self.assertEqual(len(fm.FIX), 799)

    def test_no_paroz_headword_has_ocr_marks(self):
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        hws = [e["headword_sesotho"][0]["orthographic"] for e in lex if e["entry_id"].startswith("st_PAR_")]
        self.assertEqual([h for h in hws if re.search("[éôÉÔ]", h)], [])
        self.assertTrue({"lēba", "latèla", "bōròkò", "qōsa", "-tōnana"} <= set(hws))
        self.assertEqual([h for h in hws if h.lower().startswith("lĕ")], [])  # printed lē-


if __name__ == "__main__":
    unittest.main()
