import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import add_mabille_p66 as mp  # noqa: E402


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


class MabilleP66Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = mp.load_rows(ROOT / mp.DATA)
        cls.lex = load("lexicon.json")
        cls.own = [e for e in cls.lex if e["entry_id"].startswith(mp.PREFIX)]

    def test_rows(self):
        self.assertEqual(len(self.rows), 19)
        self.assertEqual(len({r["entry_id"] for r in self.rows}), 19)
        for r in self.rows:
            mp.pos_items(r["pos"])  # every label maps
            self.assertEqual(r["page"], 66)
            self.assertTrue(r["entry_id"].startswith(mp.PREFIX))
            self.assertTrue(r["gloss"].endswith((".", "!", "?")), r)

    def test_committed_lexicon_is_applied(self):
        _, changed = mp.apply(self.lex, load("lexicon.removed.json"), self.rows)
        self.assertEqual(changed, [])
        self.assertEqual(len(self.own), 19)
        self.assertEqual({e["morphology"]["derivation"] for e in self.own}, {mp.DERIVATION})

    def test_spot_checks(self):
        by_hw = {}
        for e in self.own:
            by_hw.setdefault(e["headword_sesotho"][0]["orthographic"], []).append(e)
        tags = lambda hw: sorted((p["tag"], p.get("source_tag") or "") for e in by_hw[hw] for p in e["pos"])  # noqa: E731
        self.assertEqual(tags("Chaba"), [("adjective", "adj."), ("noun", "n."), ("verb", "v. n.")])
        self.assertEqual(tags("Cha"), [("verb", ""), ("verb", "v. n.")])
        self.assertEqual(by_hw["Chacho"][0]["senses"][0]["gloss_source"], "Mabille, read from the page image, PDF p.66")


if __name__ == "__main__":
    unittest.main()
