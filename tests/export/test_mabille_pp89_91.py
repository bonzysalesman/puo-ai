import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import add_mabille_pp89_91 as mp  # noqa: E402

HAHA = "st_MAB_B11_11f7950d_s1"


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


class MabillePp89to91Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = mp.load_rows(ROOT / mp.DATA)
        cls.lex = load("lexicon.json")
        cls.by_id = {e["entry_id"]: e for e in cls.lex}
        cls.sense = {s["sense_id"]: (e, s) for e in cls.lex for s in e["senses"]}

    def test_rows(self):
        self.assertEqual(len(self.rows), 81)
        self.assertEqual(len({r["entry_id"] for r in self.rows}), 81)
        self.assertEqual(sum(r["entry_id"].startswith(mp.PREFIX) for r in self.rows), 70)
        self.assertEqual({r["page"] for r in self.rows}, set(range(88, 92)))
        for r in self.rows:
            mp.pos_items(r["pos"])  # every label maps
            self.assertTrue(r["gloss"].endswith((".", "!", "?")), r)

    def test_committed_lexicon_is_applied(self):
        _, changed = mp.apply(self.lex, load("lexicon.removed.json"), self.rows)
        self.assertEqual(changed, [])
        for r in self.rows:
            if r["entry_id"] == HAHA:
                continue
            e = self.by_id[r["entry_id"]]
            self.assertEqual(e["senses"][0]["definition_en"], r["gloss"])
            self.assertEqual(e["senses"][0]["gloss_source"], mp.SOURCE.format(r["page"]))

    def test_haha_stays_a_sense_of_paroz_haha(self):
        host, s = self.sense[HAHA]
        self.assertEqual(host["entry_id"], "st_PAR_f528a1bd")
        self.assertIn(HAHA[:-len("_s1")], host["merged_from"])
        self.assertTrue(s["definition_en"].endswith("ho haheletsana, v. t., to make a shelter for one another."))
        self.assertNotIn(HAHA[:-len("_s1")], self.by_id)

    def test_spot_checks(self):
        own = [e for e in self.lex if e["entry_id"].startswith(mp.PREFIX)]
        by_hw = {}
        for e in own:
            by_hw.setdefault(e["headword_sesotho"][0]["orthographic"], []).append(e)
        tags = lambda hw: sorted((p["tag"], p.get("source_tag")) for e in by_hw[hw] for p in e["pos"])  # noqa: E731
        self.assertEqual(tags("Hana"), [("particle", "interr. part."), ("verb", "v. t.")])
        self.assertEqual(tags("Hao"), [("pronoun", "poss. pron.")])
        self.assertEqual(tags("Hanong"), [("adverb", None)])
        self.assertEqual(self.by_id["st_MAB_B11_405e1691"]["senses"][0]["definition_en"], "to fall, to draw, aside.")
        self.assertEqual(self.by_id["st_MAB_B11_bc40080a"]["pos"][0].get("source_tag"), "adv.")  # Hahlanō
        self.assertTrue(by_hw["Hara"][0]["senses"][0]["definition_en"].endswith("; harana, to coil one another."))

    def test_new_entry_shape_and_idempotent(self):
        row = dict(entry_id="st_MAB_P89_x", page=91, headword="Hanse", pos="n.", gloss="(d.) goose.")
        lex, changed = mp.apply([], [], [row])
        self.assertEqual(changed, ["st_MAB_P89_x"])
        self.assertEqual(lex[0]["morphology"], {"root": "Hanse", "noun_class": "unknown",
                                                "derivation": "Historical Entry (Mabille pp. 89-91)"})
        self.assertEqual(lex[0]["pos"][0]["source_tag"], "n.")
        self.assertEqual(mp.apply(lex, [], [row])[1], [])
        self.assertEqual(mp.apply([], [], [dict(row, entry_id="st_MAB_B11_gone")])[1], [])  # not ours to add


if __name__ == "__main__":
    unittest.main()
