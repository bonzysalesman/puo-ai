import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_jacottet_pos as fj  # noqa: E402


def tags(gloss):
    return [(p["tag"], p.get("features", [])) for p in fj.pos_from_gloss(gloss)]


class JacottetPosLabelTests(unittest.TestCase):
    def test_labels_and_ocr_spellings(self):
        self.assertEqual(tags("adv., softly"), [("adverb", [])])
        self.assertEqual(tags("ady., truly, certainly"), [("adverb", [])])
        self.assertEqual(tags("vonj., although, and if"), [("conjunction", [])])
        self.assertEqual(tags("con}. but"), [("conjunction", [])])
        self.assertEqual(tags("(fem., —chitjana) adj.; round"), [("adjective", [])])
        self.assertEqual(tags("int., no"), [("interjection", [])])
        self.assertEqual(tags("adv., here; (ka) koano ho, prep., on this side of"),
                         [("adverb", []), ("preposition", [])])
        self.assertEqual(tags("loc., Kimberley"), [("noun", ["locative", "proper"])])

    def test_labels_inside_a_gloss_do_not_count(self):
        self.assertEqual(tags("? verb part. with int. pron.: what? why?"), [("particle", [])])
        self.assertEqual(tags("loc. of maoba, adv., some time ago"), [("adverb", [])])
        self.assertEqual(tags("wisdom, cunning"), [])


class JacottetPosApplyTests(unittest.TestCase):
    def entry(self, eid, gloss, nc, pos="noun", extra=()):
        return {"entry_id": eid, "pos": [{"tag": t, "full": t.capitalize()} for t in (pos, *extra)],
                "morphology": {"noun_class": nc},
                "senses": [{"sense_id": f"{eid}_s1", "definition_en": gloss}]}

    def test_class_decides_noun_and_labels_add_tags(self):
        lex = [self.entry("st_JAC_a", "adv., softly", "9"),
               self.entry("st_JAC_b", "wisdom, cunning; adj., wise, cunning", "6"),
               self.entry("st_JAC_c", "laziness; adj., lazy", "6"),   # scan lost its "(6)"
               self.entry("st_JAC_d", "adv., to-morrow", "7"),
               self.entry("st_JAC_e", "shepherd", "1")]
        raw = [{"class": None}, {"class": 6}, {"class": None}, {"class": 7}, {"class": 1}]
        staged = [{"entry_id": e["entry_id"]} for e in lex]
        fj.apply(lex, raw, staged)
        got = [([p["tag"] for p in e["pos"]], e["morphology"]["noun_class"]) for e in lex]
        self.assertEqual(got, [(["adverb"], "unknown"), (["noun", "adjective"], "6"),
                               (["noun", "adjective"], "6"), (["noun", "adverb"], "7"), (["noun"], "1")])
        self.assertEqual(fj.apply(lex, raw, staged), [])

    def test_other_sources_keep_their_tags(self):
        e = self.entry("st_JAC_h", "kahare, adv., in the middle", "9")
        e["senses"].append({"sense_id": "st_MAB_x_s1", "definition_en": "in the midst"})
        fj.apply([e], [{"class": None}], [{"entry_id": "st_JAC_h"}])
        self.assertEqual([p["tag"] for p in e["pos"]], ["adverb", "noun"])


class JacottetPosDataTests(unittest.TestCase):
    def test_committed_lexicon_is_retagged(self):
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        raw = json.loads((ROOT / fj.RAW).read_text(encoding="utf-8"))
        staged = json.loads((ROOT / fj.STAGED).read_text(encoding="utf-8"))
        self.assertEqual(fj.apply(lex, raw, staged), [])
        by_hw = {e["headword_sesotho"][0]["orthographic"]: e for e in lex if e["entry_id"] == "st_JAC_d626196a"}
        self.assertEqual([p["tag"] for p in by_hw["habonolo"]["pos"]][0], "adverb")
        xrefs = {e["entry_id"]: [p["tag"] for p in e["pos"]] for e in lex if e["entry_id"] in fj.UNLABELLED}
        self.assertEqual(xrefs, fj.UNLABELLED)  # santhao adverb, kateng conjunction


if __name__ == "__main__":
    unittest.main()
