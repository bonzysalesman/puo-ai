import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipeline" / "historical"))
from fix_jacottet_lost_glosses import FIXES, apply_fixes  # noqa: E402
import repair_jacottet_fragments as rjf  # noqa: E402
import review_jacottet_fragments as review  # noqa: E402
import fix_jacottet_headwords as hw  # noqa: E402
import fix_jacottet_split_lines as sl  # noqa: E402


def entry(eid, st, defn):
    return {"entry_id": eid, "headword_english": "", "pos": [], "syllables": [st],
            "headword_sesotho": [{"orthographic": st}], "morphology": {"noun_class": "unknown"},
            "senses": [{"sense_id": f"{eid}.s1", "definition_en": defn, "sesotho_term": [st]}]}


class JacottetGlossTests(unittest.TestCase):
    def test_restores_gloss_and_consumes_fragment(self):
        lex = [entry("st_JAC_bed37609", "lentsoe", "(3)"), entry("st_JAC_frag", "wor", "d"),
               entry("st_JAC_other", "wor", "d")]
        kept, removed, fixed, _ = apply_fixes(lex, [])
        self.assertEqual(fixed, ["st_JAC_bed37609"])
        self.assertEqual(kept[0]["senses"][0]["definition_en"], "word")
        self.assertEqual(kept[0]["morphology"]["noun_class"], "3")
        self.assertEqual([e["entry_id"] for e in removed], ["st_JAC_frag"])  # only one consumed

    def test_attested_fragment_is_not_removed(self):
        lex = [entry("st_JAC_bed37609", "lentsoe", "(3)"), entry("st_JAC_frag", "wor", "d")]
        atts = [{"attestation_id": "a", "sense_id": "st_JAC_frag.s1", "corpus_id": "c"}]
        _, removed, _, notes = apply_fixes(lex, atts)
        self.assertEqual(removed, [])
        self.assertTrue(any("fragment 'wor' not found" in n for n in notes))

    def test_headword_correction_updates_terms_and_syllables(self):
        kept, _, _, _ = apply_fixes([entry("st_JAC_4af18b2a", "mokotatste", "(2)")], [])
        e = kept[0]
        self.assertEqual(e["headword_sesotho"][0]["orthographic"], "mokotatsie")
        self.assertEqual(e["syllables"], ["mokotatsie"])
        self.assertEqual(e["senses"][0]["sesotho_term"], ["mokotatsie"])

    def test_committed_lexicon_has_the_restored_glosses(self):
        path = Path(__file__).resolve().parents[2] / "data" / "lexicon.json"
        by_id = {e["entry_id"]: e for e in json.loads(path.read_text(encoding="utf-8"))}
        for eid, (gloss, *_rest) in FIXES.items():
            self.assertEqual(by_id[eid]["senses"][0]["definition_en"], gloss)


def raw(h, e, cls=None, plural=None):
    return {"headword": h, "english": e, "class": cls, "plural": plural}


def fresh(text, cont):
    return {"text": text + (" " + " ".join(cont) if cont else ""), "continuation_lines": cont,
            "book_page": 206}


class FragmentRepairTests(unittest.TestCase):
    def test_line_of_rebuilds_split_word(self):
        self.assertEqual(rjf.line_of(raw("doo", "r")), "door")
        self.assertEqual(rjf.line_of(raw("monna", "man, hus", "1", "banna")), "monna (1) banna, man, hus")

    def test_resegment_joins_continuations_and_stops_at_entries(self):
        groups = rjf.resegment([raw("lehata", "liar, decei-", "3", "mahata"), raw("v", "er"),
                                raw("neng", "? adv., when ?")])
        self.assertEqual([g[2] for g in groups], ["liar, deceiver", "? adv., when ?"])

    def test_fresh_verdict(self):
        scan = [fresh("lehata (3) mahata, liar, decei-", ["ver"]), fresh("nare (5) linare, buffalo", [])]
        self.assertEqual(rjf.fresh_verdict(scan, "lehata", "liar, decei-", "ver")[0], "agrees")
        self.assertEqual(rjf.fresh_verdict(scan, "nare", "buffalo", "neng ? adv., when ?")[0],
                         "fresh_has_no_continuation")
        self.assertEqual(rjf.fresh_verdict(scan, "lehata", "liar, decei-", "ver lehe (3) mahe, egg")[0],
                         "over_joined")

    def test_plan_only_applies_verified_groups(self):
        lex = [entry("st_JAC_a", "lehata", "liar, decei-"), entry("st_JAC_b", "v", "er"),
               entry("st_JAC_c", "nare", "buffalo"), entry("st_JAC_d", "neng", "? adv., when ?")]
        rawrecs = [raw("lehata", "liar, decei-", "3", "mahata"), raw("v", "er"),
                   raw("nare", "buffalo", "5", "linare"), raw("neng ?", "country,")]
        scan = [fresh("lehata (3) mahata, liar, decei-", ["ver"]), fresh("nare (5) linare, buffalo", [])]
        updates, removals, review, _ = rjf.plan(lex, [], rawrecs, scan)
        self.assertEqual([(u[0]["entry_id"], u[1]) for u in updates], [("st_JAC_a", "liar, deceiver")])
        self.assertEqual([e["entry_id"] for e in removals], ["st_JAC_b"])
        self.assertEqual([r[0]["entry_id"] for r in review], ["st_JAC_c"])


class ReviewedFragmentTests(unittest.TestCase):
    def test_takes_only_the_first_k_lines_and_override(self):
        lex = [entry("st_JAC_a", "katlase", ", adv, underneath,"), entry("st_JAC_b", "belo", "w"),
               entry("st_JAC_c", "ka tlase ho", ", ka tlas'a, prep.")]
        rawrecs = [raw("katlase", ", adv, underneath,"), raw("belo", "w"), raw("ka tlase ho", ", ka tlas'a, prep.")]
        kept, removed, fixed, missing, _ = review.apply_decisions(
            lex, [], rawrecs, {"st_JAC_a": (1, None)})
        self.assertEqual(fixed, ["st_JAC_a"])
        self.assertEqual(kept[0]["senses"][0]["definition_en"], "adv, underneath, below")
        self.assertEqual([e["entry_id"] for e in removed], ["st_JAC_b"])
        self.assertIn("st_JAC_c", [e["entry_id"] for e in kept])

        lex2 = [entry("st_JAC_a", "letahoa", "dran-"), entry("st_JAC_b", "kar", "d")]
        kept, *_ = review.apply_decisions(lex2, [], [raw("letahoa", "dran-", "3"), raw("kar", "d")],
                                          {"st_JAC_a": (1, "drunkard")})
        self.assertEqual(kept[0]["senses"][0]["definition_en"], "drunkard")

    def test_committed_lexicon_has_reviewed_glosses(self):
        path = Path(__file__).resolve().parents[2] / "data" / "lexicon.json"
        by_id = {e["entry_id"]: e for e in json.loads(path.read_text(encoding="utf-8"))}
        import fix_jacottet_column_audit as later  # re-checked against the scan; its glosses win
        import fix_jacottet_misread_headwords as reread
        for eid, (_k, gloss) in review.DECISIONS.items():
            if gloss and eid not in later.FIX and eid not in later.DROP and eid not in reread.FIX:
                self.assertEqual(by_id[eid]["senses"][0]["definition_en"], gloss)


class HeadwordFixTests(unittest.TestCase):
    def test_renames_refixes_pos_and_folds(self):
        lex = [entry("st_JAC_a", "Jat", "8e, adv., on"), entry("st_JAC_b", "khabane", "a fine"),
               entry("st_JAC_c", "person", "; adj., good, vir-"), entry("st_JAC_d", "tuou", "s")]
        lex[0]["pos"] = [{"tag": "noun", "full": "Noun"}]
        fixes = {"st_JAC_a": dict(headword="fatše", gloss="adv., on the ground, down", pos="adverb", evidence="x"),
                 "st_JAC_b": dict(gloss="a fine person; adj., good, virtuous", evidence="x"),
                 "st_JAC_c": dict(fold_into="st_JAC_b", evidence="x")}
        kept, removed, fixed, _ = hw.apply_fixes(lex, [], fixes, {"st_JAC_d": "tuou|s"})
        a = kept[0]
        self.assertEqual(a["headword_sesotho"][0]["orthographic"], "fatše")
        self.assertEqual(a["senses"][0]["sesotho_term"], ["fatše"])
        self.assertEqual([p["tag"] for p in a["pos"]], ["adverb"])
        self.assertEqual({e["entry_id"]: e["removed_reason"] for e in removed},
                         {"st_JAC_c": "jacottet_folded_into_st_JAC_b", "st_JAC_d": "jacottet_gloss_fragment"})

    def test_pos_list_combines_verb_features(self):
        self.assertEqual(hw.pos_list(["v. t.", "v.n.", "conj."]), [
            {"tag": "verb", "full": "Verb (transitive, intransitive)", "features": ["transitive", "intransitive"]},
            {"tag": "conjunction", "full": "Conjunction"}])

    def test_committed_hoba_has_no_noun_tag(self):
        path = Path(__file__).resolve().parents[2] / "data" / "lexicon.json"
        hoba = next(e for e in json.loads(path.read_text(encoding="utf-8")) if e["entry_id"] == "st_JAC_4273fe63")
        self.assertEqual([p["tag"] for p in hoba["pos"]], ["conjunction"])

    def test_attested_entries_are_not_removed(self):
        lex = [entry("st_JAC_b", "khabane", "a fine"), entry("st_JAC_c", "person", "; adj.")]
        atts = [{"attestation_id": "1", "sense_id": "st_JAC_c.s1", "corpus_id": "c"}]
        _, removed, _, notes = hw.apply_fixes(lex, atts, {"st_JAC_c": dict(fold_into="st_JAC_b", evidence="x")}, {})
        self.assertEqual(removed, [])
        self.assertTrue(notes)

    def test_committed_lexicon_has_fixed_headwords(self):
        path = Path(__file__).resolve().parents[2] / "data" / "lexicon.json"
        by_id = {e["entry_id"]: e for e in json.loads(path.read_text(encoding="utf-8"))}
        for eid, fx in hw.FIXES.items():
            if fx.get("fold_into"):
                self.assertNotIn(eid, by_id)
                continue
            if fx.get("headword"):
                self.assertEqual(by_id[eid]["headword_sesotho"][0]["orthographic"], fx["headword"])
            if fx.get("gloss"):
                self.assertEqual(by_id[eid]["senses"][0]["definition_en"], fx["gloss"])


class SplitLineTests(unittest.TestCase):
    def test_new_entries_fixes_and_fragment_records(self):
        lex = [entry("st_JAC_676af5e6", "ngoan", "\u2019abo (1) banab\u2019abo,"),
               entry("st_JAC_76053cdb", "brother", ", his sister")]
        staged = {"st_JAC_88ffb4a4": {"entry_id": "st_JAC_88ffb4a4"}, "st_JAC_8f531bdc": {"entry_id": "st_JAC_8f531bdc"},
                  "st_JAC_junk": {"entry_id": "st_JAC_junk"}}
        out, removed, _ = sl.apply(lex, [], staged)
        by = {e["entry_id"]: e for e in out}
        self.assertEqual(by["st_JAC_676af5e6"]["headword_sesotho"][0]["orthographic"], "ngoan'abo")
        self.assertNotIn("st_JAC_76053cdb", by)
        new = by["st_JAC_88ffb4a4"]
        self.assertEqual(new["senses"][0]["definition_en"], "banab'eno, your brother, your sister")
        self.assertEqual(new["morphology"]["noun_class"], "1")
        self.assertEqual({e["entry_id"]: e["removed_reason"] for e in removed}, {
            "st_JAC_76053cdb": "jacottet_folded_into_st_JAC_676af5e6",
            "st_JAC_8f531bdc": "jacottet_split_line_consumed",
            "st_JAC_junk": "jacottet_fragment_never_injected"})

    def test_rerun_adds_nothing(self):
        lex = [entry("st_JAC_88ffb4a4", "ngoan'eno", "banab'eno, your brother, your sister")]
        out, _, notes = sl.apply(lex, [], {})
        self.assertEqual(len([e for e in out if e["entry_id"] == "st_JAC_88ffb4a4"]), 1)
        self.assertTrue(any("already known" in n for n in notes))

    def test_committed_lexicon_has_rebuilt_entries(self):
        path = Path(__file__).resolve().parents[2] / "data"
        by_id = {e["entry_id"]: e for e in json.loads((path / "lexicon.json").read_text(encoding="utf-8"))}
        removed = {e["entry_id"] for e in json.loads((path / "lexicon.removed.json").read_text(encoding="utf-8"))}
        for eid, (headword, gloss, *_rest) in sl.NEW.items():
            self.assertEqual(by_id[eid]["headword_sesotho"][0]["orthographic"], headword)
            self.assertEqual(by_id[eid]["senses"][0]["definition_en"], gloss)
            self.assertNotIn(eid, removed)


if __name__ == "__main__":
    unittest.main()
