import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline" / "historical"))
import fix_casalis_go_pages as cg  # noqa: E402
from mark_ho_verbs import mark  # noqa: E402


def _entry(st, pos, en="Civilization", **item):
    return {"headword_english": en, "headword_sesotho": [{"orthographic": st}], "pos": [{"tag": pos, "full": pos.title(), **item}]}


class MarkHoVerbsTests(unittest.TestCase):
    def test_marks_verb_and_keeps_the_printed_label(self):
        e = _entry("ho hlalefa", "noun", source_tag="n.")
        self.assertTrue(mark(e))
        self.assertEqual(e["pos"], [{"tag": "verb", "full": "Verb", "source_tag": "n."}])
        self.assertEqual(e["english_pos"], "noun")
        self.assertFalse(mark(e))

    def test_only_the_word_ho(self):
        for st in ("hōlō", "hohle", "pono", "ho"):
            self.assertFalse(mark(_entry(st, "noun")), st)

    def test_unknown_leaves_no_english_label(self):
        e = _entry("ho loantša", "unknown")
        self.assertTrue(mark(e))
        self.assertNotIn("english_pos", e)

    def test_new_casalis_entries_come_in_as_verbs(self):
        e = cg._new(dict(entry_id="st_CAS_P180_00000000", page=180, english="Patience", pos="n.",
                         sesotho="ho mamella", gloss="ho mamella."))
        self.assertEqual((e["pos"][0]["tag"], e["pos"][0]["source_tag"], e["english_pos"]), ("verb", "n.", "noun"))

    def test_committed_lexicon_follows_the_rule(self):
        lex = json.loads((ROOT / "data/lexicon.json").read_text(encoding="utf-8"))
        self.assertEqual([e["entry_id"] for e in lex if mark(e)], [])


if __name__ == "__main__":
    unittest.main()
