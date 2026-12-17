import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import lexicon_quality as lq

DATA = Path(__file__).resolve().parents[2] / "data"


def _load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _entry(eid="e1", en="Pillow", st="sama", definition="head-rest", **extra):
    return dict({
        "entry_id": eid, "headword_english": en,
        "headword_sesotho": [{"orthographic": st}],
        "senses": [{"sense_id": eid + ".s1", "definition_en": definition}],
    }, **extra)


class CommittedLexiconQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lexicon = _load("lexicon.json")
        cls.removed = _load("lexicon.removed.json")
        cls.known = lq.load_known_ids(str(DATA / "lexicon.known_ids.txt"))
        cls.problems = {
            **lq.check_content(cls.lexicon),
            **lq.check_accounting(cls.lexicon, cls.removed, cls.known),
        }

    def _assert_clean(self, kind):
        found = self.problems[kind]
        # assertFalse, not assertEqual: a diff of thousands of IDs is unreadable.
        self.assertFalse(bool(found), f"{len(found)} {kind}, e.g. {found[:5]}")

    def test_every_entry_has_a_sesotho_headword(self):
        self._assert_clean("empty_sesotho_headwords")

    def test_no_entry_is_defined_only_as_itself(self):
        self._assert_clean("self_defined_entries")

    def test_no_placeholder_examples(self):
        self._assert_clean("placeholder_examples")

    def test_modern_spellings_match_their_entry(self):
        self._assert_clean("bad_modern_spellings")

    def test_no_entry_disappears_unexplained(self):
        self._assert_clean("unexplained_losses")

    def test_removed_and_merged_entries_stay_out(self):
        self._assert_clean("removed_but_present")
        self._assert_clean("merged_but_present")

    def test_all_ids_are_recorded(self):
        new = lq.unrecorded_ids(self.lexicon, self.removed, self.known)
        self.assertFalse(
            bool(new), f"{len(new)} new IDs, e.g. {new[:5]}; run 'make record-lexicon-ids'"
        )

    def test_none_and_null_are_real_headwords(self):
        # Casalis lists both words; a placeholder clean-up once blanked them.
        by_id = {e["entry_id"]: e["headword_english"] for e in self.lexicon}
        self.assertEqual(by_id["st_CAS_N_49f499aa"], "None")
        self.assertEqual(by_id["st_CAS_N_43810989"], "Null")


class QualityRuleTests(unittest.TestCase):
    def test_good_entry_passes(self):
        self.assertFalse(any(lq.check_content([_entry()]).values()))

    def test_empty_sesotho_headword(self):
        self.assertEqual(lq.empty_sesotho_headwords([_entry(st=" ")]), ["e1"])
        self.assertEqual(lq.empty_sesotho_headwords([_entry(headword_sesotho=[])]), ["e1"])

    def test_self_definition(self):
        e = _entry(en="lekeke", definition=" Lekeke.")
        self.assertEqual(lq.self_defined_entries([e]), ["e1"])
        e["senses"].append({"sense_id": "e1.s2", "definition_en": "a real definition"})
        self.assertEqual(lq.self_defined_entries([e]), [])

    def test_sesotho_only_entry_is_not_self_defined(self):
        self.assertEqual(lq.self_defined_entries([_entry(en="", definition="")]), [])

    def test_placeholder_example(self):
        e = _entry()
        for example, bad in (("lekeke: lekeke", True), ("Advance: ho tsoela pele", False),
                             ("He said: go.", False), ("", False), (None, False)):
            e["senses"][0]["example"] = example
            self.assertEqual(lq.placeholder_examples([e]), ["e1.s1"] if bad else [], example)

    def test_modern_spellings(self):
        definition = "kokoanyana e bitsoang molimo oa baRoa."
        for printed, modern, ok in (
            ("baRoa", "Baroa", True),
            ("sama", "samo", True),  # the headword counts too
            ("ba-Roa", "Baroa", False),  # not in the entry
            ("Roa", "Roha", False),  # only part of a word
            ("baRoa", "baRoa", False),  # no difference
            ("baRoa", "", False),
        ):
            e = _entry(definition=definition,
                       modern_spellings=[{"printed": printed, "modern": modern}])
            self.assertEqual(lq.bad_modern_spellings([e]), [] if ok else ["e1"], (printed, modern))

    def test_accounting(self):
        lexicon = [_entry("kept", merged_from=["merged"]), _entry("back")]
        got = lq.check_accounting(
            lexicon, [_entry("removed"), _entry("back")],
            {"kept", "merged", "removed", "back", "lost"},
        )
        self.assertEqual(got, {"unexplained_losses": ["lost"], "removed_but_present": ["back"],
                               "merged_but_present": []})


class RecordTests(unittest.TestCase):
    def _run(self, lexicon, known, *flags):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            (tmp / "lex.json").write_text(json.dumps(lexicon), encoding="utf-8")
            (tmp / "removed.json").write_text("[]", encoding="utf-8")
            (tmp / "ids.txt").write_text("".join(i + "\n" for i in known), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                code = lq.main(["--lexicon", str(tmp / "lex.json"), "--removed",
                                str(tmp / "removed.json"), "--known-ids", str(tmp / "ids.txt"),
                                *flags])
            return code, (tmp / "ids.txt").read_text(encoding="utf-8").split()

    def test_record_adds_new_ids(self):
        self.assertEqual(self._run([_entry("a"), _entry("b")], ["a"], "--record"), (0, ["a", "b"]))

    def test_check_alone_writes_nothing(self):
        self.assertEqual(self._run([_entry("a"), _entry("b")], ["a"]), (1, ["a"]))

    def test_record_refuses_to_hide_a_loss(self):
        self.assertEqual(self._run([_entry("b")], ["a"], "--record"), (1, ["a"]))


if __name__ == "__main__":
    unittest.main()
