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
            # Oath's Casalis text was merged into a general entry under that entry's own ID
            self.assertTrue(r["entry_id"].startswith("st_CAS_") or r["entry_id"] == "st_G21_EX_05_s1", r)
            self.assertIn(r["sesotho"].split(" (")[0].split(",")[0], r["gloss"], r)

    def test_committed_lexicon_is_applied(self):
        lexicon = load("lexicon.json")
        _, changed = cg.apply(lexicon, self.rows, {}, cg.load_modern(ROOT / cg.MODERN))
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
        self.assertEqual({x["entry_id"] for x in held} & ({r["entry_id"] for r in self.rows} | set(cg.DUPLICATES)), set())

    def test_modern_spellings_sit_beside_the_printed_form(self):
        mash = self.lex["st_CAS_M_e02b0f71"]
        self.assertEqual(mash["senses"][0]["definition_en"], "tsuakano ea lintho tse yeoang kapa tse nooang.")
        self.assertEqual(mash["modern_spellings"], [{"printed": "tsuakano", "modern": "tsoakano"},
                                                    {"printed": "yeoang", "modern": "jeoang"}])

    def test_m_pages(self):
        self.assertEqual([s["definition_en"] for s in self.lex["st_CAS_M_5133041a"]["senses"]],
                         ["machini, setimela."])  # its second sense only repeated the first
        self.assertEqual(self.lex["st_CAS_M_906985a7"]["headword_english"], "Marry")  # was held
        self.assertIn("poone ea borotho", self.lex["st_CAS_M_146a67cf"]["senses"][0]["definition_en"])
        mercy = [s for s in self.lex["def_enrich_04"]["senses"] if s["sense_id"] == "st_CAS_M_c1965278.sense_1"]
        self.assertTrue(mercy[0]["definition_en"].startswith("mohau, lerekō; to have mercy, ho hauhela;"))
        self.assertNotIn("Meritorious", self.lex["st_CAS_M_98374fcb"]["senses"][0]["definition_en"])  # split off
        self.assertEqual(self.lex["st_CAS_M_3ac03595"]["headword_english"], "Meritorious")  # was held

    def test_m_pages_153_156(self):
        self.assertEqual(self.lex["st_CAS_M_62a27500"]["headword_english"], "Midnight")
        self.assertEqual(self.lex["st_CAS_P153_53fbe5dc"]["headword_english"], "Middle")  # was missing
        self.assertEqual(self.lex["st_CAS_M_1d1cfc04"]["headword_english"], "Monastery")  # was held
        self.assertEqual(self.lex["st_CAS_M_1d1cfc04"]["merged_from"], ["st_CAS_M_39c99ff2"])
        self.assertIn("st_CAS_M_6f6c3614", self.lex["st_CAS_M_c19141ff"]["merged_from"])  # Miller
        self.assertNotIn("st_CAS_M_759df290", self.lex)  # Misquide merged into Misguide
        self.assertIn("st_CAS_M_759df290", self.lex["st_CAS_M_91da9b50"]["merged_from"])
        self.assertEqual(self.lex["st_CAS_M_cb87c250"]["modern_spellings"],
                         [{"printed": "tsuaka", "modern": "tsoaka"},
                          {"printed": "tsuakanya", "modern": "tsoakanya"}])

    def test_m_pages_157_160(self):
        self.assertEqual(self.lex["st_CAS_M_f67be553"]["headword_english"], "Morn and morning")  # was "Mor"
        self.assertEqual(self.lex["st_CAS_P158_daf34257"]["senses"][0]["definition_en"], "molomo.")  # was missing
        self.assertEqual(self.lex["st_CAS_P160_4e4279b2"]["pos"][0]["tag"], "pronoun")
        self.assertEqual(self.lex["st_CAS_M_3abc551c"]["headword_sesotho"][0]["orthographic"], "molete")  # Mule
        self.assertNotIn("Motherless", self.lex["st_CAS_M_11fd8c83"]["senses"][0]["definition_en"])  # split off
        for dup, host in (("44e62d27", "bf378aa1"), ("a2cded52", "d90630bb"),
                          ("8a69ee6c", "9b8d4c42"), ("fa0c9b2e", "906985a7")):  # Moral, Musty, Manner, Marry
            self.assertNotIn("st_CAS_M_" + dup, self.lex)
            self.assertIn("st_CAS_M_" + dup, self.lex["st_CAS_M_" + host]["merged_from"])
        self.assertIn("st_CAS_M_85bec1ff", self.lex["st_CAS_M_152f4531"]["merged_from"])  # held Morbid
        self.assertEqual(self.lex["st_CAS_M_9faf6faf"]["modern_spellings"],
                         [{"printed": "shuang", "modern": "shoang"}, {"printed": "shueng", "modern": "shoeng"}])
        morning_star = self.lex["st_CAS_P157_be5d8239"]
        self.assertEqual(morning_star["headword_sesotho"][0]["orthographic"], "Mphatlulatsane")
        self.assertEqual(morning_star["senses"][0]["definition_en"], "Mphatlulatsane")
        self.assertEqual(morning_star["modern_spellings"],
                         [{"printed": "Mphatlulatsane", "modern": "Mphatlalatsane"}])
        mote = self.lex["st_CAS_M_b8e57620"]
        self.assertEqual(mote["headword_sesotho"][0]["orthographic"], "nthoanyuna e nyenyane hahōlō-hōlō")
        self.assertEqual(mote["senses"][0]["definition_en"], "nthoanyuna e nyenyane hahōlō-hōlō.")
        self.assertEqual(mote["modern_spellings"], [{"printed": "nthoanyuna", "modern": "nthoanyana"}])
        self.assertTrue(self.lex["st_CAS_M_29730f97"]["senses"][0]["definition_en"].endswith("my mother. 'mè; your mother, 'm'ao ('mè-oa-hao); their mother, 'm'a bona, etc."))
        self.assertEqual(self.lex["st_CAS_P160_0944e69d"]["senses"][0]["definition_en"], "ea ka. oa ka. sa ka, etc.")

    def test_n_pages_161_164(self):
        naked = self.lex["st_CAS_N_7356baa4"]
        self.assertEqual(naked["headword_english"], "Nakedness")  # was "Nakednesx"
        self.assertEqual(naked["senses"][0]["definition_en"], "phollatsi, bofèèla. pōnō-pōnō.")
        self.assertEqual(self.lex["st_CAS_N_b418c439"]["senses"][0]["definition_en"],
                         "mantsue a sa utluahaleng, a sa tsebisahaleng; to speak nonsense, ho itlantla.")  # confirmed spelling
        nineteen = self.lex["st_CAS_N_13a35928"]["senses"][0]["definition_en"]
        self.assertEqual(nineteen, "leshōme le metso e robileng mono o le mong.")  # Ninety to Nobility split off
        by_en = {e["headword_english"]: e for i, e in self.lex.items() if i.startswith("st_CAS_P16")}
        for en in ("Narcotic", "Neglect", "Newish", "Nobility", "Noble"):  # were missing
            self.assertIn(en, by_en)
        self.assertEqual(by_en["Neglect"]["modern_spellings"], [{"printed": "khuahlapatsa", "modern": "khoahlapetsa"}])
        self.assertNotIn("sa hore", by_en["Nobility"]["senses"][0]["definition_en"])  # misprint left out
        self.assertNotIn("st_CAS_N_7ccad9e7", self.lex)  # "Nech"
        self.assertIn("st_CAS_N_7ccad9e7", self.lex["st_CAS_N_636aa52d"]["merged_from"])

    def test_n_o_pages_165_168(self):
        obedience = self.lex["st_CAS_O_0e15af08"]
        self.assertEqual(obedience["senses"][0]["definition_en"], "kutluo, mamelo.")  # Obedient split off
        self.assertEqual(obedience["modern_spellings"], [{"printed": "kutluo", "modern": "kutlo"}])
        oh = self.lex["st_CAS_P167_f08b3888"]
        self.assertEqual((oh["headword_english"], oh["pos"][0]["tag"]), ("O!", "interjection"))
        by_en = {e["headword_english"] for i, e in self.lex.items() if i.startswith("st_CAS_P16")}
        for en in ("Number", "Nullify", "Obedient", "Oblique", "Obsolete"):  # were missing
            self.assertIn(en, by_en)
        oath = [s["definition_en"] for s in self.lex["st_G21_EX_05"]["senses"]]
        self.assertEqual(oath, ["A solemn promise or statement of truth, often invoking God.",  # general sense kept
                                "kano, hlapanyo, hlapa; to take an oath, ho hlapanya, ana."])
        self.assertNotIn("st_CAS_O_45c3f6ad", self.lex)  # "Ohetity"
        self.assertIn("st_CAS_O_45c3f6ad", self.lex["st_CAS_O_07471822"]["merged_from"])

    def test_o_pages_169_172(self):
        odour = self.lex["st_CAS_O_784f0175"]
        self.assertEqual(odour["headword_english"], "Odour")  # was "Odowr"
        self.assertEqual(odour["senses"][0]["definition_en"], "monko, monkho, fōfōnelo.")
        self.assertIn("st_CAS_O_9113bbab", odour["merged_from"])  # "Odonr"
        self.assertNotIn("st_CAS_O_9113bbab", self.lex)
        self.assertEqual(self.lex["st_CAS_O_00827f81"]["senses"][0]["definition_en"], "eie.")  # Only split off
        self.assertEqual(self.lex["st_CAS_O_ad59480d"]["modern_spellings"], [{"printed": "bongue", "modern": "bongoe"}])
        by_en = {e["headword_english"] for i, e in self.lex.items() if i.startswith(("st_CAS_P169", "st_CAS_P17"))}
        for en in ("Oculist", "Off", "Oh!", "Old age", "On", "Opprobrious", "Orifice"):  # were missing
            self.assertIn(en, by_en)

    def test_o_pages_173_175(self):
        orthography = self.lex["st_CAS_O_010e3854"]["senses"][0]["definition_en"]
        self.assertEqual(orthography, "mokhoa o lōkileng oa ho ngola mantsue ho se phoso: mongolo.")
        self.assertEqual(self.lex["st_CAS_O_9bb11772"]["headword_english"], "Outlet")  # was "Outlt't"
        self.assertNotIn("modern_spellings", self.lex["st_CAS_O_64134b8f"])  # Overhear: not confirmed
        overcast = self.lex["st_CAS_O_48b357b4"]["senses"][0]
        self.assertEqual(overcast["definition_en"], "e kuahetsoeng ke maru.")
        self.assertEqual(overcast["example_sesotho"], "Maru a koahetse.")  # given by the reader, not the corpus
        self.assertIn("example_source", overcast)
        self.assertNotIn("st_CAS_O_8fa913d7", self.lex)  # "Oa-"
        self.assertIn("st_CAS_O_8fa913d7", self.lex["st_CAS_O_6a1b95d3"]["merged_from"])  # Ox
        by_en = {e["headword_english"]: e for i, e in self.lex.items() if i.startswith("st_CAS_P17")}
        for en in ("Otter", "Ought", "Our", "Outcast", "Outfit", "Overpower", "Own"):  # were missing
            self.assertIn(en, by_en)
        self.assertEqual(by_en["Ourselves"]["pos"][0]["tag"], "pronoun")

    def test_p_pages_176_179(self):
        # the old import stopped at O: every P entry is new
        rows = {i: e for i, e in self.lex.items() if i.startswith(("st_CAS_P176_", "st_CAS_P177_",
                                                                  "st_CAS_P178_", "st_CAS_P179_"))}
        self.assertEqual(len(rows), 116)
        by_en = {}
        for e in rows.values():
            by_en.setdefault(e["headword_english"], []).append(e)
        self.assertEqual(sorted(k for k, v in by_en.items() if len(v) > 1), ["Pale", "Pass"])
        self.assertEqual(by_en["Pastoral"][0]["senses"][0]["definition_en"], "seo e leng sa bolisa.")  # ends on p. 180
        self.assertEqual(by_en["Palate"][0]["senses"][0]["definition_en"], "lehalapa. lebaleba.")
        self.assertEqual(by_en["Particularly"][0]["pos"][0]["tag"], "adverb")  # printed "adj."
        modern = {m["printed"]: m["modern"] for m in by_en["Pain"][0]["modern_spellings"]}
        self.assertEqual(modern["hlōmōho"], "thlomoho")  # the reader's spelling
        self.assertNotIn("modern_spellings", by_en["Parotid"][0])  # manketea: not known to the reader

    def test_no_scan_text_examples(self):
        # an example without a Sesotho sentence only repeats the replaced OCR text
        left = [s["sense_id"] for e in self.lex.values() for s in e["senses"]
                if (s.get("gloss_source") or "").startswith("Casalis, read from the page image")
                and s.get("example") and not s.get("example_sesotho")]
        self.assertEqual(left, [])
        self.assertIn("example", self.lex["st_CAS_P158_13fc1bcc"]["senses"][0])  # corpus example kept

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
        add("st_CAS_M_32eebcb9", 145, {"st_CAS_M_32eebcb9": [145]})
        for eid, page, held in (
            ("st_CAS_M_32def859", 146, {"st_CAS_M_32def859": [149]}),  # held for Masterpiece
            ("st_CAS_M_8699d82a", 145, {}),  # unknown ID
            ("st_CAS_M_dcmji48f", 148, {}),
            ("st_CAS_P145_eb8d0db9", 146, {}),  # another page
            ("st_CAS_P146_dcmji48f", 146, {}),  # not a hash
        ):
            with self.assertRaises(ValueError, msg=eid):
                add(eid, page, held)


class BoilTests(unittest.TestCase):
    def test_boil_follows_the_printed_page(self):
        # The old letter B import had "sethupha" and "ho pheha", which p. 27 does not print.
        lex = {e["entry_id"]: e for e in json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))}
        noun, verb = lex["st_CAS_P27_6ea38d04"], lex["st_CAS_B_4b995f718c"]
        self.assertEqual((noun["pos"][0]["tag"], noun["senses"][0]["definition_en"]), ("noun", "lethōpa, thōpane."))
        self.assertEqual((verb["pos"][0]["tag"], verb["senses"][0]["definition_en"]),
                         ("verb", "ho bela, loèa; to cause to boil, ho belisa, loisa."))


if __name__ == "__main__":
    unittest.main()
