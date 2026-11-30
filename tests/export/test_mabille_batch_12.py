import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_mabille_batch_12 as mb  # noqa: E402


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


class MabilleBatch12Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = mb.load_rows(ROOT / mb.DATA)
        cls.lex = load("lexicon.json")
        cls.b12 = {e["entry_id"]: e for e in cls.lex if e["entry_id"].startswith(mb.PREFIX)}

    def test_rows(self):
        self.assertEqual(len(self.rows), 177)
        self.assertEqual(len({r["entry_id"] for r in self.rows}), 177)
        for r in self.rows:
            mb.pos_items(r["pos"])  # every label maps
            self.assertTrue(r["gloss"].endswith((".", "!")), r)
            self.assertIn(r["page"], range(92, 97))

    def test_committed_lexicon_is_applied(self):
        _, newly_removed, changed = mb.apply(self.lex, load("lexicon.removed.json"), self.rows)
        self.assertEqual((newly_removed, changed), ([], []))
        self.assertEqual(len(self.b12), 177)

    def test_no_pos_fragment_in_glosses(self):
        frag = re.compile(r"^(?:[vV]\.|[tn]\.|t,|n,|r\.)|\b[vV]{2}\b")
        self.assertEqual([e["entry_id"] for e in self.b12.values()
                          if frag.search(e["senses"][0]["definition_en"])], [])

    def test_spot_checks(self):
        hw = {e["headword_sesotho"][0]["orthographic"]: e for e in self.b12.values()}
        self.assertTrue({"Haramorao", "Hèhla", "Hōbōsa", "Hōjana"} <= set(hw))
        self.assertEqual([p["tag"] for p in hw["Hōbōsa"]["pos"]], ["verb"])
        self.assertEqual(hw["Hōbōsa"]["morphology"]["root"], "Hōbōsa")
        for gone in ("Vv", "Tisa", "Hasa-hasana"):
            self.assertNotIn(gone, hw)

    def test_fragments_are_removed_not_reinjected(self):
        removed = {e["entry_id"] for e in load("lexicon.removed.json") if e.get("removed_reason") == mb.REASON}
        self.assertEqual(len(removed), 17)
        self.assertFalse(removed & set(self.b12))

    def test_new_entry_shape(self):
        lex, removed, changed = mb.apply([], [], [dict(entry_id="st_MAB_B12_x", page=93, headword="Hèla",
                                                       pos="v. t.", gloss="to mow.")])
        e = lex[0]
        self.assertEqual((removed, changed), ([], ["st_MAB_B12_x"]))
        self.assertEqual(e["pos"][0]["features"], ["transitive"])
        self.assertEqual(e["pos"][0]["source_tag"], "v. t.")
        self.assertEqual(e["senses"][0]["gloss_source"], "Mabille, re-read from the page image, PDF p.93")
        self.assertEqual(mb.apply(lex, [], [dict(entry_id="st_MAB_B12_x", page=93, headword="Hèla",
                                                  pos="v. t.", gloss="to mow.")])[2], [])


if __name__ == "__main__":
    unittest.main()
