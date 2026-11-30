import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_paroz_noun_class as nc  # noqa: E402


def entry(eid, tag, klass, line_sense=True):
    return {"entry_id": eid, "pos": [{"tag": tag, "full": tag.title()}],
            "morphology": {"root": "x", "noun_class": klass},
            "senses": [{"sense_id": f"{eid}_s1" if line_sense else "st_JAC_x_s1", "definition_en": "x"}]}


class ClassFromLineTests(unittest.TestCase):
    def test_ocr_spellings(self):
        cases = {
            "khomo (li-) n. cl.5, ox, cow, cattle": "5",
            "léhaha (ma-) n. ¢l.3, cave": "3",
            "pula (i-) n. ci.5, rain": "5",
            "Rôlôbè (li-) n. 3.5, pig": "5",
            "molisana (ba-) n. cl. L herdboy [dim. of mälisa]": "1",
            "pôndè (li-) n. cl.S, pound [A. pond]": "5",
            "bahôlô, n.plur. d. 1, parents": "1",
            "ntlé (matlô) n. cl.5 and 3, hut, house": "5 and 3",
            "khaitseli (bo- or li-) n. cl.1 ot 5, brother of a woman": "1 or 5",
            "bohalé (ma-) n. ‘cl. 6, anger, violence": "6",
            "hae, adv., at home": None,
            "ahléla (ahlétse) v.t., to judge [from hé cl.5]": None,
        }
        for line, want in cases.items():
            self.assertEqual(nc.class_from_line(line), want, line)

    def test_apply(self):
        raw = [{"_raw": "khomo (li-) n. cl.5, ox"}, {"_raw": "hae, adv., at home"},
               {"_raw": "bata, v.i., to be cold"}]
        staged = [{"entry_id": "st_PAR_a"}, {"entry_id": "st_PAR_b"}, {"entry_id": "st_PAR_c"}]
        lex = [entry("st_PAR_a", "noun", "9"), entry("st_PAR_b", "adverb", "9"),
               entry("st_PAR_c", "verb", "2", line_sense=False)]
        self.assertEqual(nc.apply(lex, raw, staged), [("st_PAR_a", "9", "5"), ("st_PAR_b", "9", "unknown")])
        self.assertEqual(lex[2]["morphology"]["noun_class"], "2")  # holds another source's sense
        self.assertEqual(nc.apply(lex, raw, staged), [])


class DataTests(unittest.TestCase):
    def test_committed_lexicon(self):
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        raw = json.loads((ROOT / nc.RAW).read_text(encoding="utf-8"))
        staged = json.loads((ROOT / nc.STAGED).read_text(encoding="utf-8"))
        self.assertEqual(nc.apply(lex, raw, staged), [])
        par = [e for e in lex if e["entry_id"].startswith("st_PAR_")]
        printed = re.compile(r"[1-6]( (and|or) [1-6])?")
        nouns = [e for e in par if any(p["tag"] == "noun" for p in e["pos"])]
        self.assertEqual([e["entry_id"] for e in nouns if not printed.fullmatch(e["morphology"]["noun_class"])], [])
        self.assertEqual(len(nouns), 445)
        own = lambda e: all(s["sense_id"].startswith(e["entry_id"]) for s in e["senses"])  # noqa: E731
        others = {e["morphology"]["noun_class"] for e in par if e not in nouns and own(e)}
        self.assertEqual(others, {"unknown"})
        by_hw = {e["headword_sesotho"][0]["orthographic"]: e["morphology"]["noun_class"] for e in nouns}
        self.assertEqual([by_hw[h] for h in ("bōhòbè", "ntlō", "khaitseli", "qhoboshēanē", "metsi")],
                         ["6", "5 and 3", "1 or 5", "5", "3"])


if __name__ == "__main__":
    unittest.main()
