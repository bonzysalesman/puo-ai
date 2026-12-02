import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_mabille_batch_11 as mb  # noqa: E402


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


class MabilleBatch11Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = mb.load_rows(ROOT / mb.DATA)
        cls.lex = load("lexicon.json")
        cls.by_id = {e["entry_id"]: e for e in cls.lex}
        cls.sense = {s["sense_id"]: (e, s) for e in cls.lex for s in e["senses"]}

    def test_rows(self):
        self.assertEqual(len(self.rows), 45)
        self.assertEqual(len({r["entry_id"] for r in self.rows}), 45)
        self.assertEqual({r["page"] for r in self.rows}, {87, 88})
        for r in self.rows:
            mb.pos_items(r["pos"])  # every label maps
            self.assertTrue(r["gloss"].endswith((".", "!", "?")), r)

    def test_committed_lexicon_is_applied(self):
        _, newly_removed, changed = mb.apply(self.lex, load("lexicon.removed.json"), self.rows)
        self.assertEqual((newly_removed, changed), ([], []))
        for r in self.rows:
            e, s = self.sense[r["entry_id"]] if r["entry_id"].endswith("_s1") else \
                (self.by_id[r["entry_id"]], self.by_id[r["entry_id"]]["senses"][0])
            self.assertEqual(s["definition_en"], r["gloss"])
            self.assertEqual(s["gloss_source"], mb.SOURCE.format(r["page"]))
            if r["entry_id"].endswith("_s1"):
                self.assertIn(r["entry_id"][:-len("_s1")], e["merged_from"])

    def test_every_batch_11_entry_is_read(self):
        import add_mabille_pp89_91 as pp
        read = {r["entry_id"] for r in self.rows} | {r["entry_id"] for r in pp.load_rows(ROOT / pp.DATA)}
        own = {eid for eid in self.by_id if eid.startswith("st_MAB_B11_")}
        self.assertEqual(own - read, set())
        self.assertEqual(len(own), 45)
        removed = {e["entry_id"] for e in load("lexicon.removed.json") if e.get("removed_reason") == mb.REASON}
        self.assertEqual(removed, set(mb.FRAGMENTS))

    def test_spot_checks(self):
        tags = lambda eid: [(p["tag"], p.get("source_tag")) for p in self.by_id[eid]["pos"]]  # noqa: E731
        self.assertEqual(tags("st_MAB_B11_b22d957b"), [("verb", "v. t.")])           # Haba, was v. n.
        self.assertEqual(tags("st_MAB_B11_bf7cb8fe"), [("preposition", "locat. prep.")])
        self.assertEqual(tags("st_MAB_B11_dc6c9f13"), [("pronoun", None)])
        self.assertIn("ha e se, except", self.sense["st_MAB_B11_a49fd60d_s1"][1]["definition_en"])
        g = [e for e in self.lex if e["entry_id"].startswith(mb.PREFIX)]
        self.assertEqual(sorted(e["headword_sesotho"][0]["orthographic"] for e in g),
                         ["Galasi", "Gansi", "Gauda", "Goa", "Goè"])
        self.assertEqual({e["morphology"]["derivation"] for e in g}, {mb.DERIVATION})


if __name__ == "__main__":
    unittest.main()
