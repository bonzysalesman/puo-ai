import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import rebuild_jacottet_verbs as rv  # noqa: E402

RECORDS = rv.parse(ROOT / rv.REVIEWED)


def rec(stem, **kw):
    return next(r for r in RECORDS if r["stem"] == stem and all(r[k] == v for k, v in kw.items()))


def verb(eid, hw, gloss):
    return {"entry_id": eid, "headword_english": "", "pos": [{"tag": "verb", "full": "Verb"}],
            "headword_sesotho": [{"orthographic": hw}], "syllables": [hw],
            "morphology": {"root": hw[3:], "derivation": "", "noun_class": "15"},
            "senses": [{"sense_id": f"{eid}_s1", "definition_en": gloss, "sesotho_term": [hw]}]}


class ParseTests(unittest.TestCase):
    def test_lines(self):
        ahu = rec("ahu")
        self.assertEqual((ahu["page"], ahu["perfect"], ahu["labels"], ahu["gloss"]),
                         (211, "ahile", ["t."], "to build, to dwell"))
        self.assertEqual([p["full"] for p in rv.pos(ahu)], ["Verb (transitive)"])
        self.assertEqual(rv.derivation(rec("bitsetsa")),
                         "Historical Entry (Jacottet 1906); transitivity:doubly_transitive; "
                         "species:directive; perfect:bitselitse")
        self.assertEqual(rec("bitsetsa")["gloss"],
                         "to call (somebody) on behalf of (somebody); also biletsa (bilelitse)")
        self.assertEqual(rec("ngosa")["gloss"], "to accuse, to beg; also qosa")
        fella = rec("fella")
        self.assertEqual([p.get("features") for p in rv.pos(fella)], [["transitive", "intransitive"]])

    def test_greeting_and_present(self):
        g = rec("lumela", perfect=None)
        self.assertEqual((rv.headword(g), g["gloss"]), ("lumela", "lumelang, good day! good bye!"))
        self.assertEqual(rv.pos(g)[0]["tag"], "interjection")
        self.assertEqual(rv.headword(rec("ntse")), "ntse")

    def test_every_page_is_transcribed(self):
        self.assertEqual(sorted({r["page"] for r in RECORDS}), list(range(211, 226)))
        self.assertEqual(len(RECORDS), 479)


class PairTests(unittest.TestCase):
    def test_pairs_by_headword_gloss_and_misreading(self):
        records = [rec("bua", gloss="to speak, to say"), rec("bua", gloss="to skin"),
                   rec("supa"), rec("betla"), rec("bina")]
        lex = [verb("st_JAC_skin", "ho bua", "to skin"),
               verb("st_JAC_speak", "ho bua", "to speak, to say"),
               verb("st_JAC_supu", "ho supu", ". t, to show, to point at; to be seven"),
               verb("st_JAC_bac1cb69", "ho make", "a fire betla ( betlile), t., to chisel, to carve bina ..."),
               verb("st_JAC_junk", "ho the", "cattle)")]
        att = [{"attestation_id": "a1", "sense_id": "st_JAC_junk_s1"}]
        out, _, newly, counts = rv.apply(lex, [], att, records)
        by_id = {e["entry_id"]: e for e in out}
        self.assertEqual(by_id["st_JAC_skin"]["senses"][0]["definition_en"], "to skin")
        self.assertEqual(by_id["st_JAC_speak"]["senses"][0]["definition_en"], "to speak, to say")
        self.assertEqual(by_id["st_JAC_supu"]["headword_sesotho"][0]["orthographic"], "ho supa")
        self.assertEqual(by_id["st_JAC_bac1cb69"]["headword_sesotho"][0]["orthographic"], "ho betla")
        self.assertEqual([e["entry_id"] for e in newly], ["st_JAC_junk"])
        self.assertEqual(att, [])
        self.assertEqual(counts["added"], 1)  # bina
        again = rv.apply(out, [], [], records)
        self.assertEqual((again[3]["updated"], again[3]["added"], again[3]["removed"]), (0, 0, 0))


class DataTests(unittest.TestCase):
    def test_committed_lexicon_matches_the_transcription(self):
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        removed = json.loads((ROOT / "data/lexicon.removed.json").read_text(encoding="utf-8"))
        out, _, newly, counts = rv.apply(lex, removed, [], RECORDS)
        self.assertEqual((counts["updated"], counts["added"], len(newly)), (0, 0, 0))
        built = [e for e in lex if any(str(s.get("gloss_source", "")).startswith("Jacottet 1906, verb list")
                                       for s in e["senses"])]
        self.assertEqual(len(built), len(RECORDS))
        run_on = re.compile(r"[a-zšô]{3,} \([a-zšô]{4,}\), tt?\.,")  # a second verb inside a gloss
        self.assertEqual([e["entry_id"] for e in built if run_on.search(e["senses"][0]["definition_en"])], [])


if __name__ == "__main__":
    unittest.main()
