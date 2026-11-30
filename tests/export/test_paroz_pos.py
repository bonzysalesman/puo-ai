import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_paroz_pos as fp  # noqa: E402


def tags(line):
    return [(p["tag"], p.get("features", [])) for p in fp.pos_from_line(line)]


class ParozPosLineTests(unittest.TestCase):
    def test_verbs_including_ocr_spellings(self):
        self.assertEqual(tags("ahléla (ahlétse) v.t., to judge"), [("verb", ["transitive"])])
        self.assertEqual(tags("hlda (hidéle) v,t., to ascend"), [("verb", ["transitive"])])
        for line in ("alama (alamile). v.i., to brood", "béla (bélile) v.1., to boil",
                     "ana (anne) V.i., to sweat", "tsoha (tiohile) v..i, to get frightened",
                     "aroha (aréhile) vi, to get divided", "bola (bolile) v.n., to mould"):
            self.assertEqual(tags(line), [("verb", ["intransitive"])], line)
        item = fp.pos_from_line("néa (netle) w.tt., to give to, to hand")[0]
        self.assertEqual((item["tag"], item["features"], item["source_tag"]), ("verb", ["transitive"], "v.tt."))
        self.assertEqual(tags("ota (otile) to become lean"), [("verb", [])])

    def test_several_labels_in_order(self):
        self.assertEqual(tags("feta (fetile) v.t., to surpass ; v.1., to pass"),
                         [("verb", ["transitive"]), ("verb", ["intransitive"])])
        self.assertEqual(tags("bohlalé (ma- ) n. cl.6, wisdom, cunning ; adj., wise, cunning"),
                         [("noun", []), ("adjective", [])])
        self.assertEqual(tags("ké, verb.part., it is ; ké'ng? interr. adv., why ?"),
                         [("particle", []), ("adverb", [])])

    def test_ignores_etymologies_glosses_and_cross_references(self):
        self.assertEqual(tags("chésa (chésitse) v.t., to burn [from hé cha, to burn, v.i.]"),
                         [("verb", ["transitive"])])
        self.assertEqual(tags("ha, prep., at (followed by a poss. pron.)"), [("preposition", [])])
        self.assertEqual(tags("Jéthd (no plur.) n. cl.3, something ; generally used after a neg.v., with"),
                         [("noun", [])])
        self.assertEqual(tags("kapélé, see pélé"), [])
        self.assertEqual(tags("bona, to see)"), [])


class ParozNounLabelOcrTests(unittest.TestCase):
    def test_noun_label_ocr_spellings(self):
        for line in ("bohalé (ma-) n. ‘cl. 6, anger, violence ; adj., angry",
                     "léhaha (ma-) n. ¢l.3, cave", "Rôlôbè (li-) n. 3.5, pig"):
            self.assertEqual(fp.pos_from_line(line)[0]["tag"], "noun", line)
        self.assertEqual([p["tag"] for p in fp.pos_from_line(
            "bohalé (ma-) n. ‘cl. 6, anger, violence ; adj., angry")], ["noun", "adjective"])


class ParozPosApplyTests(unittest.TestCase):
    def entry(self, eid, pos, sense_ids):
        return {"entry_id": eid, "pos": pos, "senses": [{"sense_id": s} for s in sense_ids]}

    def test_replaces_default_noun_and_keeps_other_sources(self):
        noun = [{"tag": "noun", "full": "Noun"}]
        lex = [self.entry("st_PAR_a", list(noun), ["st_PAR_a_s1"]),
               self.entry("st_PAR_b", noun + [{"tag": "adverb", "full": "Adverb"}], ["st_PAR_b_s1", "st_MAB_x_s1"]),
               self.entry("st_PAR_c", list(noun), ["st_PAR_c_s1"])]
        staged = [{"entry_id": "st_PAR_a"}, {"entry_id": "st_PAR_b"}, {"entry_id": "st_PAR_c"}]
        raw = [{"_raw": "ahléla (ahlétse) v.t., to judge"}, {"_raw": "hata (hatile) v.t., to tread"},
               {"_raw": "kapélé, see pélé"}]
        changes = fp.apply(lex, raw, staged)
        self.assertEqual([c[0] for c in changes], ["st_PAR_a", "st_PAR_b"])
        self.assertEqual([p["full"] for p in lex[0]["pos"]], ["Verb (transitive)"])
        self.assertEqual([p["full"] for p in lex[1]["pos"]], ["Adverb", "Verb (transitive)"])
        self.assertEqual(lex[2]["pos"], noun)
        self.assertEqual(fp.apply(lex, raw, staged), [])  # safe to re-run

    def test_committed_lexicon_is_retagged(self):
        lex = json.loads((ROOT / "data" / "lexicon.json").read_text(encoding="utf-8"))
        raw = json.loads((ROOT / fp.RAW).read_text(encoding="utf-8"))
        staged = json.loads((ROOT / fp.STAGED).read_text(encoding="utf-8"))
        self.assertEqual(fp.apply(lex, raw, staged), [])
        by_id = {e["entry_id"]: e for e in lex}
        self.assertEqual(by_id["st_PAR_4f5e2cae"]["pos"][0]["full"], "Verb (transitive)")  # ahléla


if __name__ == "__main__":
    unittest.main()
