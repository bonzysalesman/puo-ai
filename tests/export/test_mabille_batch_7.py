import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_mabille_batch_7 as mb  # noqa: E402


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


class MabilleBatch7Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = mb.load_rows(ROOT / mb.DATA)
        cls.lex = load("lexicon.json")
        cls.by_id = {e["entry_id"]: e for e in cls.lex}
        cls.sense = {s["sense_id"]: (e, s) for e in cls.lex for s in e["senses"]}

    def test_rows(self):
        self.assertEqual(len(self.rows), 40)
        self.assertEqual(len({r["entry_id"] for r in self.rows}), 40)
        self.assertEqual(sum(r["entry_id"].endswith("_s1") for r in self.rows), 0)
        for r in self.rows:
            mb.pos_items(r["pos"])  # every label maps
            self.assertTrue(r["entry_id"].startswith(mb.PREFIX))
            self.assertEqual(r["page"], 67)
            self.assertTrue(r["gloss"].endswith((".", "!", "?")), r)

    def test_committed_lexicon_is_applied(self):
        lex, changed = mb.apply(self.lex, load("lexicon.removed.json"), self.rows)
        self.assertEqual((len(lex), changed), (len(self.lex), []))
        for r in self.rows:
            e, s = self.sense[r["entry_id"]] if r["entry_id"].endswith("_s1") else \
                (self.by_id[r["entry_id"]], self.by_id[r["entry_id"]]["senses"][0])
            self.assertEqual(s["definition_en"], r["gloss"])
            if r["entry_id"].endswith("_s1"):
                self.assertIn(r["entry_id"][:-len("_s1")], e["merged_from"])

    def test_every_batch_7_entry_is_read(self):
        own = {eid for eid in self.by_id if eid.startswith(mb.PREFIX)}
        self.assertEqual(own - {r["entry_id"] for r in self.rows}, set())
        self.assertEqual(len(own), 40)

    def test_spot_checks(self):
        hw = lambda eid: self.by_id[eid]["headword_sesotho"][0]["orthographic"]  # noqa: E731
        self.assertEqual([hw(mb.PREFIX + x) for x in ("6ba8cbe3", "f4523fba", "3e1e4d8f", "9318462b")],
                         ["Chachōlōtsa", "Chafōtsa", "Chamèlla", "Chè"])
        self.assertEqual(self.by_id[mb.PREFIX + "95179786"]["senses"][0]["definition_en"], "a species of lizzard.")
        self.assertEqual([(p["tag"], p.get("source_tag")) for p in self.by_id[mb.PREFIX + "f4523fba"]["pos"]],
                         [("verb", "v. r.")])  # Chafōtsa, v. r.


if __name__ == "__main__":
    unittest.main()
