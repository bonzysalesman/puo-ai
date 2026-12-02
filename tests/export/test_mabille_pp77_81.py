import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import add_mabille_pp77_81 as mp  # noqa: E402


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


class MabillePp77to81Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = mp.load_rows(ROOT / mp.DATA)
        cls.lex = load("lexicon.json")
        cls.own = {e["entry_id"]: e for e in cls.lex if e["entry_id"].startswith(mp.PREFIX)}

    def test_rows(self):
        self.assertEqual(len(self.rows), 109)
        self.assertEqual(len({r["entry_id"] for r in self.rows}), 109)
        self.assertEqual({r["page"] for r in self.rows}, set(range(77, 82)))
        for r in self.rows:
            mp.pos_items(r["pos"])  # every label maps
            self.assertTrue(r["gloss"].endswith((".", "!", "?")), r)
        self.assertEqual((self.rows[0]["headword"], self.rows[-1]["headword"]), ("Falimèha", "Fina"))

    def test_committed_lexicon_is_applied(self):
        _, newly_removed, changed = mp.apply(self.lex, load("lexicon.removed.json"), self.rows)
        self.assertEqual((newly_removed, changed), ([], []))
        self.assertEqual(len(self.own), 109)

    def test_fina_takes_the_b10_fragments(self):
        removed = {e["entry_id"] for e in load("lexicon.removed.json") if e.get("removed_reason") == mp.REASON}
        self.assertEqual(removed, set(mp.FRAGMENTS))
        self.assertFalse(removed & {e["entry_id"] for e in self.lex})
        fina = next(e for e in self.own.values() if e["headword_sesotho"][0]["orthographic"] == "Fina")
        self.assertTrue(fina["senses"][0]["definition_en"].endswith(
            "finahana, v. n., to contract, to shrivel up, to shrink; finahanya, v. t., to contract."))

    def test_spot_checks(self):
        by_hw = {e["headword_sesotho"][0]["orthographic"]: e for e in self.own.values()}
        tags = lambda hw: [(p["tag"], p.get("source_tag")) for p in by_hw[hw]["pos"]]  # noqa: E731
        self.assertEqual(tags("Fenetha"), [("verb", "v. r.")])
        self.assertEqual(tags("Fethe"), [("verb", None)])
        self.assertEqual(tags("Fèrèko"), [("noun", "n.")])
        self.assertEqual(by_hw["Fèrèko"]["senses"][0]["definition_en"], "(d.) fork.")
        self.assertEqual(by_hw["Fihla"]["senses"][0]["gloss_source"], "Mabille, read from the page image, PDF p.81")

    def test_new_entry_shape_and_idempotent(self):
        row = dict(entry_id="st_MAB_P77_x", page=80, headword="Ferene", pos="n.", gloss="(d.) stray animal.")
        lex, removed, changed = mp.apply([], [], [row])
        self.assertEqual((removed, changed), ([], ["st_MAB_P77_x"]))
        self.assertEqual(lex[0]["morphology"], {"root": "Ferene", "noun_class": "unknown",
                                                "derivation": "Historical Entry (Mabille pp. 77-81)"})
        self.assertEqual(mp.apply(lex, [], [row])[1:], ([], []))


if __name__ == "__main__":
    unittest.main()
