"""Every committed split dataset must conform to its own schema.

Before Phase 0 only lexicon.json was checked; corpus.json and attestations.json
could drift from their schemas without CI noticing.
"""

import copy
import json
import unittest
from pathlib import Path

from phase0_backfill import (
    LEGACY_METHOD,
    backfill_attestations,
    drop_empty_form_fields,
    repair_corpus,
    verse_code_from_source,
)

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover
    Draft202012Validator = None

ROOT = Path(__file__).resolve().parents[2]


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


@unittest.skipIf(Draft202012Validator is None, "jsonschema is not installed")
class SplitDatasetSchemaTests(unittest.TestCase):
    def _assert_valid(self, schema_rel, data_rel):
        validator = Draft202012Validator(_load(schema_rel))
        errors = list(validator.iter_errors(_load(data_rel)))
        sample = [f"{list(e.path)[:2]}: {e.message}" for e in errors[:5]]
        self.assertEqual(errors, [], f"{len(errors)} errors in {data_rel}, e.g. {sample}")

    def test_corpus_conforms(self):
        self._assert_valid("schemas/corpus.schema.json", "data/corpus.json")

    def test_attestations_conform(self):
        self._assert_valid("schemas/attestations.schema.json", "data/attestations.json")

    def test_quarantine_rows_carry_a_reason(self):
        for rel in ("data/attestations.quarantine.json", "data/corpus.quarantine.json"):
            path = ROOT / rel
            if not path.exists():
                continue
            missing = [r for r in _load(rel) if not r.get("quarantine_reason")]
            self.assertEqual(missing, [], f"{rel}: {len(missing)} rows without quarantine_reason")

    def test_no_blank_form_fields(self):
        blanks = [
            (e["entry_id"], k)
            for e in _load("data/lexicon.json")
            for f in e.get("headword_sesotho", [])
            for k in ("tone_marked", "ipa", "tone_pattern")
            if k in f and not str(f[k]).strip()
        ]
        self.assertEqual(blanks, [], f"{len(blanks)} blank form fields, e.g. {blanks[:5]}")


class BackfillTests(unittest.TestCase):
    def test_verse_codes(self):
        self.assertEqual(verse_code_from_source("JW Bible - Psalm 103:12"), "v19103012")
        self.assertEqual(verse_code_from_source("JW Bible - Gen2 (2:7)"), "v1002007")
        self.assertEqual(verse_code_from_source("JW Bible - Romans 13:7"), "v45013007")
        self.assertIsNone(verse_code_from_source("Genesis 29"))
        self.assertIsNone(verse_code_from_source("JW Bible - Habakkuk 1:1"))
        self.assertIsNone(verse_code_from_source(""))

    def test_drop_empty_form_fields(self):
        lex = [{"headword_sesotho": [{"orthographic": "hlaba", "tone_marked": "hlābā", "ipa": "", "tone_pattern": " "}]}]
        self.assertEqual(drop_empty_form_fields(lex), 2)
        self.assertEqual(lex[0]["headword_sesotho"][0], {"orthographic": "hlaba", "tone_marked": "hlābā"})

    def test_attestation_backfill_labels_without_guessing(self):
        lex = [{"senses": [{"sense_id": "s1", "sesotho_term": ["phela", "phetha"]}]}]
        corpus = [{"corpus_id": "c1", "sesotho_text": "O ne a phela hantle."}]
        atts = [
            {"attestation_id": "a1", "sense_id": "s1", "corpus_id": "c1", "score": 1.0},
            {"attestation_id": "a2", "sense_id": "s1", "corpus_id": "c1", "method": "x", "match_terms": []},
        ]
        self.assertEqual(backfill_attestations(lex, corpus, atts), 1)
        self.assertEqual(atts[0]["method"], LEGACY_METHOD)
        self.assertEqual(atts[0]["match_terms"], ["phela"])
        self.assertEqual(atts[1]["method"], "x")

    def test_corpus_repair_quarantines_only_unlinked_rows(self):
        corpus = [
            {"corpus_id": "c1", "source": "Manual Entry", "sesotho_text": "a", "english_text": "b"},
            {"corpus_id": "c2", "source": "Manual Entry", "sesotho_text": "a", "english_text": "b"},
            {"corpus_id": "c3", "source": "JW Bible - Gen2 (2:2)", "ref": "", "sesotho_text": "a", "english_text": "b"},
        ]
        atts = [{"corpus_id": "c2"}]
        kept, quarantined, filled = repair_corpus(copy.deepcopy(corpus), atts)
        self.assertEqual([r["corpus_id"] for r in kept], ["c2", "c3"])
        self.assertEqual(quarantined[0]["quarantine_reason"], "missing_ref_unlinked")
        self.assertEqual(kept[0]["ref"], "")
        self.assertEqual(kept[1]["ref"], "v1002002")
        self.assertEqual(filled, 1)

    def test_backfill_is_idempotent(self):
        lex = [{"headword_sesotho": [{"orthographic": "x", "ipa": ""}], "senses": [{"sense_id": "s", "sesotho_term": ["x"]}]}]
        corpus = [{"corpus_id": "c", "source": "NKJV - Romans 13:7", "ref": "", "sesotho_text": "x", "english_text": "y"}]
        atts = [{"attestation_id": "a", "sense_id": "s", "corpus_id": "c"}]
        drop_empty_form_fields(lex)
        backfill_attestations(lex, corpus, atts)
        corpus, _, _ = repair_corpus(corpus, atts)
        snapshot = copy.deepcopy((lex, corpus, atts))
        self.assertEqual(drop_empty_form_fields(lex), 0)
        self.assertEqual(backfill_attestations(lex, corpus, atts), 0)
        corpus, q, filled = repair_corpus(corpus, atts)
        self.assertEqual((q, filled), ([], 0))
        self.assertEqual((lex, corpus, atts), snapshot)


if __name__ == "__main__":
    unittest.main()
