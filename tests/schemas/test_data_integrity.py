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


class CasalisHeadwordQualityTests(unittest.TestCase):
    """Casalis A-F entries must keep full Sesotho phrases, not fragments."""

    def test_injected_af_headwords_are_complete(self):
        import re
        from pipeline.historical.repair_casalis_headwords import is_clean_headword

        bad = []
        for entry in _load("lexicon.json"):
            if not re.match(r"st_CAS_(AF|B|C|D|E|F)_", entry.get("entry_id", "")):
                continue
            headword = entry["headword_sesotho"][0]["orthographic"]
            if not is_clean_headword(headword):
                bad.append((entry["entry_id"], entry["headword_english"], headword))
        self.assertEqual(
            bad, [], f"{len(bad)} truncated/garbled Casalis A-F headwords: {bad[:5]}"
        )

    def test_staged_af_headwords_are_complete(self):
        import glob
        import re
        from pipeline.historical.repair_casalis_headwords import (
            _orthographic,
            is_clean_headword,
        )

        bad = []
        for path in sorted(glob.glob("historical/staged/staged_casalis_*_final.json")):
            letter = re.search(r"_casalis_([a-z]+)_final", path)
            if not letter or letter.group(1) not in {"a", "b", "c", "d", "e", "f"}:
                continue
            with open(path, encoding="utf-8") as f:
                for entry in json.load(f):
                    headword = _orthographic(entry)
                    if not is_clean_headword(headword):
                        bad.append((path, entry.get("entry_id"), headword))
        self.assertEqual(
            bad, [], f"{len(bad)} truncated/garbled staged A-F headwords: {bad[:5]}"
        )

    def test_held_fragments_are_not_injected(self):
        from pipeline.historical.repair_casalis_headwords import is_clean_headword

        held = json.loads(
            (Path(__file__).resolve().parents[2] / "historical/staged/staged_casalis_af_held.json")
            .read_text(encoding="utf-8")
        )
        lexicon = {entry["entry_id"]: entry for entry in _load("lexicon.json")}
        leaked = []
        for entry in held:
            injected = lexicon.get(entry["entry_id"])
            if injected is None:
                continue
            headword = injected["headword_sesotho"][0]["orthographic"]
            if not is_clean_headword(headword):
                leaked.append((entry["entry_id"], headword))
        self.assertEqual(leaked, [], f"{len(leaked)} held fragments were injected: {leaked[:5]}")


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
