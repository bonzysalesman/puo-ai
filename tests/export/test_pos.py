import json
import unittest

from pos import FEATURES, TAGS, canonicalize_pos


class CanonicalizePosTests(unittest.TestCase):
    def tags(self, value):
        return [(p["tag"], p.get("features")) for p in canonicalize_pos(value)]

    def test_abbreviations_map_to_word_classes(self):
        self.assertEqual(self.tags(["n."]), [("noun", None)])
        self.assertEqual(self.tags([{"tag": "adj.", "full": "Adj."}]), [("adjective", None)])
        self.assertEqual(self.tags("prep."), [("preposition", None)])

    def test_verb_qualifiers_become_features(self):
        self.assertEqual(self.tags(["v. t."]), [("verb", ["transitive"])])
        self.assertEqual(self.tags(["v. n."]), [("verb", ["intransitive"])])
        self.assertEqual(self.tags(["v. (pass)"]), [("verb", ["passive"])])
        self.assertEqual(self.tags(["n. phrase"]), [("noun", ["phrase"])])

    def test_qualifier_in_full_label_is_kept(self):
        got = canonicalize_pos([{"tag": "pronoun", "full": "Pronoun (Possessive)"}])
        self.assertEqual(got, [{"tag": "pronoun", "full": "Pronoun (possessive)",
                                "features": ["possessive"]}])

    def test_combined_tags_split_and_dedupe(self):
        self.assertEqual(self.tags("n., v."), [("noun", None), ("verb", None)])
        self.assertEqual(self.tags(["v. / n.", "noun"]), [("verb", None), ("noun", None)])

    def test_source_tag_preserved_and_idempotent(self):
        once = canonicalize_pos(["v. t."])
        self.assertEqual(once[0]["source_tag"], "v. t.")
        self.assertEqual(canonicalize_pos(once), once)

    def test_unknown_dropped_when_real_class_present(self):
        self.assertEqual(self.tags(["unknown", "noun"]), [("noun", None)])
        self.assertEqual(self.tags(["unknown"]), [("unknown", None)])

    def test_unrecognised_input_is_unknown_not_guessed(self):
        self.assertEqual(canonicalize_pos(["v. xyz"])[0]["tag"], "unknown")

    def test_schema_enums_match_module(self):
        with open("schemas/lexicon.schema.json", encoding="utf-8") as f:
            pos_schema = json.load(f)["items"]["properties"]["pos"]["items"]["properties"]
        self.assertEqual(pos_schema["tag"]["enum"], TAGS)
        self.assertEqual(pos_schema["features"]["items"]["enum"], FEATURES)


if __name__ == "__main__":
    unittest.main()
