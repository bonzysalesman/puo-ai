import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_paroz_leftovers as fl  # noqa: E402


def entry(eid, st, defn):
    return {"entry_id": eid, "headword_english": "", "pos": [{"tag": "noun", "full": "Noun"}],
            "headword_sesotho": [{"orthographic": st}], "syllables": [st], "morphology": {"root": st},
            "senses": [{"sense_id": f"{eid}_s1", "definition_en": defn, "sesotho_term": [st]}]}


class ParozLeftoverTests(unittest.TestCase):
    def test_reattaches_fragments_and_removes_index_and_xrefs(self):
        lex = [entry("st_PAR_4a265ed4", "béhlok6a", "preciousness ; adj., precious, valuable"),
               entry("st_PAR_dcde6208", "[from", "[from hé hloka, to want, to need]"),
               entry("st_PAR_33edcdbf", "Abbreviations", "Abbreviations, 30 : 3-5 ; 39"),
               entry("st_PAR_0a34d60d", "kapélé", "kapélé, see pélé"),
               entry("st_PAR_94f49cb2", "tdnana", "—tdnana, very large, huge"),
               entry("st_PAR_x", "buka", "book")]
        out, removed, notes = fl.apply(lex)
        self.assertEqual(notes, [])  # only hosts of fragments present are needed
        self.assertEqual([e["entry_id"] for e in out], ["st_PAR_4a265ed4", "st_PAR_94f49cb2", "st_PAR_x"])
        self.assertEqual(out[0]["senses"][0]["definition_en"],
                         "preciousness ; adj., precious, valuable [from hé hloka, to want, to need]")
        self.assertEqual({e["entry_id"]: e["removed_reason"] for e in removed},
                         {"st_PAR_dcde6208": "paroz_split_line_consumed",
                          "st_PAR_33edcdbf": "paroz_grammar_index",
                          "st_PAR_0a34d60d": "paroz_cross_reference"})
        self.assertEqual(out[1]["headword_sesotho"][0]["orthographic"], "-tônana")
        self.assertEqual(out[1]["pos"][0]["tag"], "adjective")
        again, removed2, _ = fl.apply(out)
        self.assertEqual(again[0]["senses"][0]["definition_en"], out[0]["senses"][0]["definition_en"])
        self.assertEqual(removed2, [])

    def test_fragment_without_host_is_kept(self):
        out, removed, notes = fl.apply([entry("st_PAR_dcde6208", "[from", "[from hé hloka, to want, to need]")])
        self.assertEqual([e["entry_id"] for e in out], ["st_PAR_dcde6208"])
        self.assertEqual(removed, [])
        self.assertEqual(notes, ["st_PAR_4a265ed4: host not found; kept st_PAR_dcde6208"])

    def test_leaves_image_rereads_alone(self):
        host = entry("st_PAR_4a265ed4", "bōhlòkŏa", "cl.6, preciousness [from hō hlòka, to want, to need]")
        host["senses"][0]["gloss_source"] = "Paroz 1946, re-read from the page image, p.241"
        khona = entry("st_PAR_03bc8fc5", "khòna", "in ē ka khòna, it must be")
        khona["senses"][0]["gloss_source"] = "Paroz 1946, re-read from the page image, p.247"
        frag = entry("st_PAR_dcde6208", "[from", "[from hé hloka, to want, to need]")
        out, removed, _ = fl.apply([host, khona, frag])
        self.assertEqual(out[0]["senses"][0]["definition_en"], "cl.6, preciousness [from hō hlòka, to want, to need]")
        self.assertEqual((out[1]["headword_sesotho"][0]["orthographic"], out[1]["senses"][0]["definition_en"]),
                         ("khòna", "in ē ka khòna, it must be"))
        self.assertEqual([e["entry_id"] for e in removed], ["st_PAR_dcde6208"])

    def test_committed_data_is_clean(self):
        lex = {e["entry_id"]: e for e in json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))}
        removed = {e["entry_id"] for e in json.loads((ROOT / "data/lexicon.removed.json").read_text(encoding="utf-8"))}
        gone = set(fl.APPEND) | fl.INDEX | fl.XREF
        self.assertEqual(gone & set(lex), set())
        self.assertEqual(gone - removed, set())
        self.assertTrue(lex["st_PAR_4a265ed4"]["senses"][-1]["definition_en"].endswith("to want, to need]"))
        self.assertEqual(lex["st_PAR_03bc8fc5"]["headword_sesotho"][0]["orthographic"], "khona")


if __name__ == "__main__":
    unittest.main()
