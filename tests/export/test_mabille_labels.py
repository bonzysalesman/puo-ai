import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_mabille_labels as ml  # noqa: E402


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def entry(eid, gloss="x", tags=("noun",)):
    return {"entry_id": eid, "pos": [{"tag": t, "full": t.title()} for t in tags],
            "headword_sesotho": [{"orthographic": "x"}], "syllables": ["x"],
            "morphology": {"root": "x", "noun_class": "14"},
            "senses": [{"sense_id": f"{eid}_s1", "definition_en": gloss, "sesotho_term": ["x"]}]}


class LabelTests(unittest.TestCase):
    def test_norm_label(self):
        self.assertEqual([ml.norm_label(x) for x in ("v.t.", "v. n.", "interr. pron.", "n.")],
                         ["v. t.", "v. n.", "interr. pron.", "n."])

    def test_pos_for(self):
        labels = {"st_MAB_DEMO_a": ["v.t."], "st_MAB_B10_b": [""], "st_MAB_B9_c": ["v. t."], "st_MAB_DEMO_d": ["noun"]}
        got = ml.pos_for(entry("st_MAB_DEMO_a"), labels)
        self.assertEqual((got[0]["tag"], got[0]["features"], got[0]["source_tag"]), ("verb", ["transitive"], "v. t."))
        self.assertEqual(ml.pos_for(entry("st_MAB_B10_b", "ho re fipha, to go out"), labels)[0]["tag"], "verb")
        self.assertIsNone(ml.pos_for(entry("st_MAB_B9_c"), labels))      # batch 9 is to be re-read
        self.assertIsNone(ml.pos_for(entry("st_MAB_DEMO_d"), labels))    # no printed label known
        merged = entry("st_MAB_DEMO_a")
        merged["senses"].append({"sense_id": "st_PAR_x_s1"})
        self.assertIsNone(ml.pos_for(merged, labels))                    # holds another dictionary's sense

    def test_apply_sets_class_unknown_and_is_idempotent(self):
        lex = [entry("st_MAB_DEMO_a")]
        lex, removed, changes = ml.apply(lex, [], {"st_MAB_DEMO_a": ["v.n."]})
        self.assertEqual(lex[0]["morphology"]["noun_class"], "unknown")
        self.assertEqual(removed, [])
        self.assertEqual(ml.apply(lex, [], {"st_MAB_DEMO_a": ["v.n."]})[2], [])


class CommittedDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lex = load("lexicon.json")
        cls.by_id = {e["entry_id"]: e for e in cls.lex}

    def test_applied(self):
        lex, removed, changes = ml.apply(self.lex, load("lexicon.removed.json"), ml.staged_labels())
        self.assertEqual((removed, changes), ([], []))

    def test_fragments_removed_and_merged(self):
        removed = {e["entry_id"] for e in load("lexicon.removed.json") if e.get("removed_reason") == ml.REASON}
        self.assertEqual(removed, set(ml.FRAGMENTS))
        self.assertFalse(removed & set(self.by_id))
        gloss = lambda eid: self.by_id[eid]["senses"][0]["definition_en"]  # noqa: E731
        self.assertIn("no strength or courage for the work; iphokolla", gloss(ml.FOKOLA))
        self.assertIn("; fōkōtsa, v. t., to diminish", gloss(ml.FOKOLA))
        self.assertTrue(gloss(ml.FOSA).endswith("to drive a calf away from its mother, that it may not suck anymore."))
        self.assertIn("pèrè e fora litsèbè", gloss("st_MAB_B10_2f6a4d96"))

    def test_spot_checks(self):
        hw = lambda eid: self.by_id[eid]["headword_sesotho"][0]["orthographic"]  # noqa: E731
        tags = lambda eid: [(p["tag"], p.get("source_tag")) for p in self.by_id[eid]["pos"]]  # noqa: E731
        self.assertEqual(tags("st_MAB_DEMO_5f545b13"), [("verb", "v. t.")])     # Batōla
        self.assertEqual(tags("st_MAB_DEMO_e0bdcc83"), [("prefix", None)])
        self.assertEqual([hw("st_MAB_DEMO_e0bdcc83"), hw("st_MAB_BATLISA"), hw("st_MAB_B10_9abc77d4")],
                         ["Bo", "Batlisa", "Finyèla"])
        mab = [e for e in self.lex if e["entry_id"].startswith("st_MAB_")]
        self.assertEqual([e["entry_id"] for e in mab if re.search(r"\(\d\)", e["headword_sesotho"][0]["orthographic"])
                          and not e["entry_id"].startswith(("st_MAB_B9_", "st_MAB_B10_"))], [])
        self.assertEqual([e["entry_id"] for e in mab if len(e["headword_sesotho"][0]["orthographic"]) > 1 and e["headword_sesotho"][0]["orthographic"].isupper()], [])


if __name__ == "__main__":
    unittest.main()
