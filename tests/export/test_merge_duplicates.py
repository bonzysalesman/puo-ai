import unittest

from merge_duplicate_entries import merge_duplicates


def entry(eid, en, st, senses, pos=("noun",)):
    return {
        "entry_id": eid, "headword_english": en,
        "headword_sesotho": [{"orthographic": st, "tone_marked": "", "ipa": "", "tone_pattern": ""}],
        "pos": [{"tag": p, "full": p.capitalize()} for p in pos],
        "syllables": [st], "morphology": {"root": "", "derivation": "", "noun_class": ""},
        "thesaurus": {"synonyms_en": [], "antonyms_en": [], "synonyms_st": [], "antonyms_st": []},
        "senses": [{"sense_id": sid, "definition_en": d, "sesotho_term": [st]} for sid, d in senses],
    }


class MergeDuplicatesTests(unittest.TestCase):
    def test_merges_same_english_and_sesotho(self):
        lex = [
            entry("a", "Barrel", "faki", [("a.1", "a container")]),
            entry("b", "Barrel", "faki", [("b.1", "the tube of a gun")], pos=("noun", "verb")),
        ]
        out, atts, review, _ = merge_duplicates(lex, [])
        self.assertEqual(len(out), 1)
        self.assertEqual([s["sense_id"] for s in out[0]["senses"]], ["a.1", "b.1"])
        self.assertEqual([p["tag"] for p in out[0]["pos"]], ["noun", "verb"])
        self.assertEqual(out[0]["merged_from"], ["b"])
        self.assertEqual(review, [])

    def test_modern_spellings_are_kept(self):
        lex = [entry("a", "Inn", "ntlō", [("a.1", "one")]), entry("b", "Inn", "ntlō", [("b.1", "two")])]
        pair = {"printed": "ntlō", "modern": "ntlo"}
        other = {"printed": "two", "modern": "2"}
        lex[0]["modern_spellings"] = [pair]
        lex[1]["modern_spellings"] = [pair, other]
        out, _, _, _ = merge_duplicates(lex, [])
        self.assertEqual(out[0]["modern_spellings"], [pair, other])

    def test_identical_sense_is_folded_and_attestation_relinked(self):
        lex = [
            entry("a", "Night", "bosiu", [("a.1", "The dark period.")]),
            entry("b", "Night", "bosiu", [("b.1", "the dark period")]),
        ]
        atts = [  # 2 vs 2 attestations: tie goes to the earlier entry, "a"
            {"attestation_id": "x", "sense_id": "a.1", "corpus_id": "c1"},
            {"attestation_id": "w", "sense_id": "a.1", "corpus_id": "c3"},
            {"attestation_id": "y", "sense_id": "b.1", "corpus_id": "c2"},
            {"attestation_id": "z", "sense_id": "b.1", "corpus_id": "c1"},  # same pair after relink
        ]
        out, atts_out, _, stats = merge_duplicates(lex, atts)
        self.assertEqual([s["sense_id"] for s in out[0]["senses"]], ["a.1"])
        self.assertEqual({(a["sense_id"], a["corpus_id"]) for a in atts_out},
                         {("a.1", "c1"), ("a.1", "c2"), ("a.1", "c3")})
        self.assertEqual(stats["attestations_dropped_as_duplicate"], 1)

    def test_keeper_is_entry_with_most_attestations(self):
        lex = [
            entry("a", "Bone", "lesapo", [("a.1", "hard tissue")]),
            entry("b", "Bone", "lesapo", [("b.1", "skeleton part")]),
        ]
        atts = [{"attestation_id": "x", "sense_id": "b.1", "corpus_id": "c1"}]
        out, _, _, _ = merge_duplicates(lex, atts)
        self.assertEqual(out[0]["entry_id"], "b")
        self.assertEqual(out[0]["merged_from"], ["a"])

    def test_sesotho_only_homographs_are_not_merged(self):
        lex = [
            entry("j1", "", "holo", [("j1.1", "great, big")]),
            entry("j2", "", "holo", [("j2.1", "my grandfather")]),
        ]
        out, _, review, stats = merge_duplicates(lex, [])
        self.assertEqual(len(out), 2)
        self.assertEqual(review[0]["headword_sesotho"], "holo")
        self.assertEqual(stats["sesotho_only_groups_left_for_review"], 1)


if __name__ == "__main__":
    unittest.main()
