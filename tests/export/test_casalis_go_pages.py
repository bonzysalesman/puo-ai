import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_casalis_go_pages as cg  # noqa: E402


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


class CasalisGoPagesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = cg.load_rows(ROOT / cg.DATA)
        cls.lex = {e["entry_id"]: e for e in load("lexicon.json")}

    def test_rows(self):
        self.assertEqual(len({r["entry_id"] for r in self.rows}), len(self.rows))
        for r in self.rows:
            cg.pos_items(r["pos"])  # every label maps
            self.assertTrue(r["entry_id"].startswith("st_CAS_"), r)
            self.assertIn(r["sesotho"].split(" (")[0].split(",")[0], r["gloss"], r)

    def test_committed_lexicon_is_applied(self):
        lexicon = load("lexicon.json")
        _, changed = cg.apply(lexicon, self.rows, {})
        self.assertEqual(changed, [])
        senses = {s["sense_id"]: s for e in self.lex.values() for s in e["senses"]}
        for r in self.rows:
            eid = r["entry_id"]
            if eid in cg.LEX_DUPLICATES:  # removed from lexicon intentionally
                continue
            s = senses[eid[:-3] + ".sense_1"] if eid.endswith("_s1") else self.lex[eid]["senses"][0]
            self.assertEqual(s["gloss_source"], cg.SOURCE.format(r["page"]))

    def test_read_entries_are_no_longer_held(self):
        held = json.loads((ROOT / cg.HELD).read_text(encoding="utf-8"))
        self.assertEqual({x["entry_id"] for x in held} & {r["entry_id"] for r in self.rows}, set())

    def test_spot_checks(self):
        hall = self.lex["st_CAS_H_53aa261d"]
        self.assertEqual(hall["headword_sesotho"][0]["orthographic"], "kamore e khōlōhali")
        halt = self.lex["st_CAS_H_3fd493b2"]["senses"][0]["definition_en"]
        self.assertEqual(halt, "(to stop) ho èma, ho re futla; n. kèmo, kemiso.")
        self.assertEqual(self.lex["st_CAS_H_4dce726d"]["headword_english"], "Hallucination")  # was held
        self.assertNotIn("Hark", self.lex["st_CAS_H_245f11bc"]["senses"][0]["definition_en"])
        harvest = [s for s in self.lex["st_G8_003"]["senses"] if s["sense_id"] == "st_CAS_H_d8e4c44c.sense_1"]
        self.assertEqual(harvest[0]["definition_en"], "kotulo, nako ea kotulo; v. ho kotula.")  # Hash split off
        self.assertEqual(self.lex["st_CAS_H_48d34b44"]["headword_english"], "Haughtiness")  # was held

    def test_new_entry_id_must_belong_to_its_page(self):
        def add(eid, page, held=None):
            row = dict(entry_id=eid, page=page, english="Maker", pos="n.", sesotho="moetsi", gloss="moetsi.")
            cg.check_new_id(row, held or {})

        add("st_CAS_P146_eb8d0db9", 146)
        add("st_CAS_H_32eebcb9", 145, {"st_CAS_H_32eebcb9": [145]})
        add("st_CAS_M_8699d82a", 145)  # legacy letter M row
        add("st_CAS_P140_34bc203e", 139)  # legacy Lion row with a P140 id
        for eid, page, held in (
            ("st_CAS_H_32def859", 146, {"st_CAS_H_32def859": [149]}),  # held for another page
            ("st_CAS_X_8699d82a", 145, {}),  # unknown ID
            ("st_CAS_M_8699d82a", 149, {}),  # legacy exception only covers pp. 145-148
            ("st_CAS_P145_eb8d0db9", 146, {}),  # another page
            ("st_CAS_P146_dcmji48f", 146, {}),  # not a hash
        ):
            with self.assertRaises(ValueError, msg=eid):
                add(eid, page, held)


if __name__ == "__main__":
    unittest.main()
