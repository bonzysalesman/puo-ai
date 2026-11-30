import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_mabille_pos as fm  # noqa: E402


class MabillePosTests(unittest.TestCase):
    def test_retags_once(self):
        e = {"entry_id": "st_MAB_B9_5acb88f6", "pos": [{"tag": "noun", "full": "Noun"}],
             "morphology": {"noun_class": "9"}}
        self.assertEqual(fm.apply([e]), [("st_MAB_B9_5acb88f6", ["noun"], ["conjunction"])])
        self.assertEqual(([p["tag"] for p in e["pos"]], e["morphology"]["noun_class"]),
                         (["conjunction"], "unknown"))
        self.assertEqual(fm.apply([e]), [])

    def test_committed_lexicon_is_retagged(self):
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        self.assertEqual(fm.apply(lex), [])


if __name__ == "__main__":
    unittest.main()
