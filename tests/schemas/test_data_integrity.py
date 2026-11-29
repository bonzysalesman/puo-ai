import json
import tempfile
import unittest
from pathlib import Path

from integrity import check_integrity, make_unique_sense_id
from inject_historical_entries import inject_staged_entries_split

DATA = Path(__file__).resolve().parents[2] / "data"


def _load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


class DataIntegrityTests(unittest.TestCase):
    """The committed split datasets must be referentially sound."""

    @classmethod
    def setUpClass(cls):
        cls.problems = check_integrity(
            _load("lexicon.json"), _load("corpus.json"), _load("attestations.json")
        )

    def _assert_clean(self, kind):
        found = self.problems[kind]
        self.assertEqual(found, [], f"{len(found)} {kind}, e.g. {found[:5]}")

    def test_entry_ids_unique(self):
        self._assert_clean("duplicate_entry_ids")

    def test_sense_ids_globally_unique(self):
        self._assert_clean("duplicate_sense_ids")

    def test_corpus_and_attestation_ids_unique(self):
        self._assert_clean("duplicate_corpus_ids")
        self._assert_clean("duplicate_attestation_ids")

    def test_attestations_resolve(self):
        self._assert_clean("dangling_sense_refs")
        self._assert_clean("dangling_corpus_refs")

    def test_no_junk_entries(self):
        # NKJV list only, so the result doesn't depend on the machine's /usr/share/dict.
        from delete_junk_entries import classify
        from headword_check import load_wordlist
        words = load_wordlist(["sources/nkjv_wordlist.txt"])
        junk = [e["entry_id"] for e in _load("lexicon.json") if classify(e, words)[0] == "junk"]
        self.assertEqual(junk, [], f"{len(junk)} junk entries, e.g. {junk[:5]}")

    def test_no_duplicate_english_sesotho_headword_pairs(self):
        # Sesotho-only headwords may legitimately repeat (homographs).
        from merge_duplicate_entries import headword_key
        import collections
        keys = collections.Counter(headword_key(e) for e in _load("lexicon.json"))
        dups = sorted(k for k, n in keys.items() if n > 1 and k[0])
        self.assertEqual(dups, [], f"{len(dups)} shared pairs, e.g. {dups[:5]}")


class UniqueSenseIdTests(unittest.TestCase):
    def test_qualifies_and_avoids_taken(self):
        taken = {"e1.act_01"}
        self.assertEqual(make_unique_sense_id("e1", "act_01", taken), "e1.act_01_2")
        self.assertEqual(make_unique_sense_id("e2", "e9.sense_1", taken), "e2.sense_1")

    def test_inject_renames_colliding_sense_id_and_keeps_attestation(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            existing = [{
                "entry_id": "old", "headword_english": "Pillow",
                "headword_sesotho": [{"orthographic": "sama"}], "pos": [],
                "senses": [{"sense_id": "act_01", "definition_en": "head-rest",
                            "sesotho_term": ["sama"]}],
            }]
            (tmp / "lexicon.json").write_text(json.dumps(existing), encoding="utf-8")
            (tmp / "corpus.json").write_text("[]", encoding="utf-8")
            (tmp / "attestations.json").write_text("[]", encoding="utf-8")
            staged = [{
                "headword_english": ["Refuse"], "pos": ["verb"],
                "headword_sesotho": {"orthographic": "hana"},
                "senses": [{
                    "sense_id": "act_01", "definition": "to refuse",
                    "usage_examples": [{"sesotho": "A hana.", "english": "He refused.",
                                        "source": "JW Bible - Gen39 (Verse v8)"}],
                }],
            }]
            (tmp / "staged.json").write_text(json.dumps(staged), encoding="utf-8")

            inject_staged_entries_split(
                lexicon_file=str(tmp / "lexicon.json"),
                corpus_file=str(tmp / "corpus.json"),
                attestations_file=str(tmp / "attestations.json"),
                staged_files=[str(tmp / "staged.json")],
            )

            lexicon = json.loads((tmp / "lexicon.json").read_text(encoding="utf-8"))
            corpus = json.loads((tmp / "corpus.json").read_text(encoding="utf-8"))
            atts = json.loads((tmp / "attestations.json").read_text(encoding="utf-8"))
            problems = check_integrity(lexicon, corpus, atts)
            self.assertEqual(problems["duplicate_sense_ids"], [])
            self.assertEqual(problems["dangling_sense_refs"], [])
            self.assertEqual(len(atts), 1)
            new_sid = lexicon[1]["senses"][0]["sense_id"]
            self.assertNotEqual(new_sid, "act_01")
            self.assertEqual(atts[0]["sense_id"], new_sid)


if __name__ == "__main__":
    unittest.main()
