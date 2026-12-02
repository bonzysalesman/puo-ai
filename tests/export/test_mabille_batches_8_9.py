import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_mabille_batches_8_9 as mb  # noqa: E402


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


class MabilleBatches89Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = mb.load_rows(ROOT / mb.DATA)
        cls.lex = load("lexicon.json")
        cls.own = {e["entry_id"]: e for e in cls.lex if e["entry_id"].startswith(mb.PREFIXES)}
        cls.sense = {s["sense_id"]: s for e in cls.lex for s in e["senses"]}

    def test_rows(self):
        self.assertEqual(len(self.rows), 209)
        self.assertEqual(len({r["entry_id"] for r in self.rows}), 209)
        for r in self.rows:
            mb.pos_items(r["pos"])  # every label maps
            self.assertTrue(r["gloss"].endswith((".", "!", "?")), r)
            self.assertIn(r["page"], range(68, 77))

    def test_committed_lexicon_is_applied(self):
        staged = [s for p in mb.STAGED for s in json.loads((ROOT / p).read_text(encoding="utf-8"))]
        _, newly_removed, changed = mb.apply(self.lex, load("lexicon.removed.json"), self.rows, staged)
        self.assertEqual((newly_removed, changed), ([], []))
        self.assertEqual(len(self.own), 199)
        for r in self.rows:
            s = self.sense.get(r["entry_id"]) or next(
                s for s in self.own[r["entry_id"]]["senses"] if s["sense_id"].endswith(r["entry_id"] + "_s1"))
            self.assertEqual(s["definition_en"], r["gloss"])

    def test_no_entry_left_as_default_noun(self):
        unlabelled = [eid for eid, e in self.own.items()
                      if [p["tag"] for p in e["pos"]] == ["noun"] and not e["pos"][0].get("source_tag")]
        printed_none = [r["entry_id"] for r in self.rows if r["pos"] == "=noun"]  # Cheli, Daemane, E-se-mang
        self.assertEqual(sorted(unlabelled), sorted(printed_none))
        self.assertEqual(len(printed_none), 3)
        frag = re.compile(r"^(?:[vV]\.|[tn]\.|t,|n,|r\.)")
        self.assertEqual([eid for eid, e in self.own.items() if frag.search(e["senses"][0]["definition_en"])], [])

    def test_removed(self):
        removed = [e for e in load("lexicon.removed.json") if e.get("removed_reason", "").startswith(mb.REASON)]
        self.assertEqual(len(removed), 11)
        self.assertFalse({e["entry_id"] for e in removed} & set(self.own))
        self.assertFalse(set(mb.DROP_SENSES) & set(self.sense))

    def test_spot_checks(self):
        by_hw = {}
        for e in self.own.values():
            by_hw.setdefault(e["headword_sesotho"][0]["orthographic"], []).append(e)
        tags = lambda hw: sorted((p["tag"], p.get("source_tag")) for e in by_hw[hw] for p in e["pos"])  # noqa: E731
        self.assertEqual(tags("Eka-eka"), [("verb", "v. n.")])
        self.assertEqual(tags("E(è)ge"), [("noun", "n.")])
        self.assertEqual(tags("Eka"), [("conjunction", "conj."), ("verb", "v. t."), ("verb", "v. t.")])
        self.assertEqual(tags("Chemane"), [("noun", "n.")])
        self.assertEqual(by_hw["Chemane"][0]["senses"][0]["definition_en"], "boys.")
        for gone in ("Eks", "Eee", "Ekeba", "Emplos", "Choa"):
            self.assertNotIn(gone, by_hw)
        self.assertEqual(self.sense["st_MAB_B8_155ca032_s1"]["definition_en"], "(d.) money.")  # merged into chelete

    def test_new_entry_shape(self):
        row = dict(entry_id="st_MAB_B9_x", page=74, headword="Ere", pos="conj.", gloss="when, whereas.")
        lex, removed, changed = mb.apply([], [], [row])
        self.assertEqual((removed, changed), ([], ["st_MAB_B9_x"]))
        self.assertEqual(lex[0]["morphology"]["derivation"], "Historical Entry (Mabille Batch 9)")
        self.assertEqual(lex[0]["pos"][0]["source_tag"], "conj.")
        self.assertEqual(mb.apply(lex, [], [row])[2], [])


if __name__ == "__main__":
    unittest.main()
