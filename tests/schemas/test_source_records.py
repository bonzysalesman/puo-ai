"""Phase 1: every entry and corpus row has an explicit, valid source."""

import json
import unittest
from pathlib import Path

from build_source_records import (
    SOURCES,
    attribute,
    build_records,
    corpus_source_id,
    model_sense_ids,
    read_method,
)

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover
    Draft202012Validator = None

ROOT = Path(__file__).resolve().parents[2]


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class CommittedSourceDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = _load("data/sources.json")
        cls.records = _load("data/source_records.json")
        cls.lexicon = _load("data/lexicon.json")
        cls.corpus = _load("data/corpus.json")
        cls.source_ids = {s["source_id"] for s in cls.sources}

    @unittest.skipIf(Draft202012Validator is None, "jsonschema is not installed")
    def test_schemas(self):
        for schema, data in (("schemas/sources.schema.json", self.sources),
                             ("schemas/source_records.schema.json", self.records)):
            errors = list(Draft202012Validator(_load(schema)).iter_errors(data))
            self.assertEqual(errors, [], f"{schema}: {[e.message for e in errors[:5]]}")

    def test_ids_unique(self):
        self.assertEqual(len(self.source_ids), len(self.sources))
        rec_ids = [r["record_id"] for r in self.records]
        self.assertEqual(len(rec_ids), len(set(rec_ids)))

    def test_every_entry_has_a_current_record(self):
        covered = {r["entry_id"] for r in self.records if r["status"] == "current"}
        missing = [e["entry_id"] for e in self.lexicon if e["entry_id"] not in covered]
        self.assertEqual(missing, [], f"{len(missing)} entries without a source record; run `make source-records`")

    def test_records_point_at_real_things(self):
        entries = {e["entry_id"] for e in self.lexicon}
        bad = [r["record_id"] for r in self.records
               if r["entry_id"] not in entries or r["source_id"] not in self.source_ids]
        self.assertEqual(bad, [], f"{len(bad)} dangling records, e.g. {bad[:5]}")

    def test_every_corpus_row_has_a_known_source(self):
        bad = [c["corpus_id"] for c in self.corpus if c.get("source_id") not in self.source_ids]
        self.assertEqual(bad, [], f"{len(bad)} corpus rows without a valid source_id; run `make source-records`")

    def test_committed_records_are_current(self):
        self.assertEqual(self.sources, SOURCES, "sources.json is stale; run `make source-records`")
        self.assertEqual(self.records, build_records(self.lexicon),
                         "source_records.json is stale; run `make source-records`")

    def test_no_dictionary_takes_credit_for_model_senses(self):
        mixed = {e["entry_id"] for e in self.lexicon if model_sense_ids(e)}
        split = {r["entry_id"] for r in self.records if r["record_id"].endswith("__gemini_conversation")}
        self.assertEqual(mixed, split)
        self.assertIn("st_G1_007", mixed)  # Night

    def test_model_output_is_never_evidential(self):
        leaky = [s["source_id"] for s in self.sources if s["kind"] == "model_generated" and s["evidential"]]
        self.assertEqual(leaky, [])


class AttributionRuleTests(unittest.TestCase):
    def _e(self, eid, derivation="Historical Entry", cites=()):
        return {"entry_id": eid, "morphology": {"derivation": derivation},
                "senses": [{"sense_id": f"{eid}.s{i}", "gloss_source": c} for i, c in enumerate(cites)] or
                          [{"sense_id": f"{eid}.s0"}]}

    def test_citation_beats_prefix(self):
        e = self._e("st_MAB_B4_abc", cites=["Mabille, re-read from the page image, PDF p.54"])
        self.assertEqual(attribute(e)[:2], ("mabille_sed", "explicit"))

    def test_prefix_when_nothing_named(self):
        self.assertEqual(attribute(self._e("st_CAS_M_abc"))[:2], ("casalis_esv", "id_prefix"))

    def test_conversation_ids_are_inferred_not_asserted(self):
        for eid in ("st_G1_01", "st_EX21_03", "st_A_02", "st_ENG_MED_01"):
            self.assertEqual(attribute(self._e(eid))[:2], ("gemini_conversation", "id_pattern_inferred"), eid)

    def test_conversation_casalis_is_flagged(self):
        sid, how, flags = attribute(self._e("conv_flat_1234abcd"))
        self.assertEqual(sid, "casalis_esv")
        self.assertIn("transcribed_in_model_conversation", flags)

    def test_unknown_stays_unknown(self):
        self.assertEqual(attribute(self._e("entry_0123456789abcdef"))[:2], ("legacy_unattributed", "none"))

    def test_multi_source_entry_gets_one_record_per_source(self):
        e = self._e("st_JAC_x", "Historical Entry (Jacottet 1906)",
                    ["Jacottet 1906, checked against the column OCR", "Mabille, re-read from the page image, PDF p.88"])
        recs = build_records([e])
        self.assertEqual(sorted(r["source_id"] for r in recs), ["jacottet_1906", "mabille_sed"])
        self.assertTrue(all(r["attribution"] == "explicit" and "flags" not in r for r in recs))
        mab = next(r for r in recs if r["source_id"] == "mabille_sed")
        self.assertEqual(mab["locator"], {"pdf_page": 88})

    def test_model_senses_get_their_own_record(self):
        # Night: Gemini's own sense, plus the Casalis sense merged into the entry.
        e = self._e("st_G1_007", "Primary noun", [None, "Casalis, read from the page image, PDF p.164"])
        recs = {r["source_id"]: r for r in build_records([e])}
        self.assertEqual(set(recs), {"casalis_esv", "gemini_conversation"})
        self.assertEqual(recs["casalis_esv"]["attribution"], "explicit")
        self.assertEqual(recs["gemini_conversation"]["record_id"], "rec_st_G1_007__gemini_conversation")
        self.assertNotIn("citations", recs["gemini_conversation"])
        self.assertEqual(model_sense_ids(e), ["st_G1_007.s0"])
        # Hand-staged Casalis text under an ID of the same shape stays Casalis.
        staged = self._e("st_A_001", "Historical Entry (Casalis)")
        self.assertEqual([r["source_id"] for r in build_records([staged])], ["casalis_esv"])

    def test_merged_ids_become_records_for_the_surviving_entry(self):
        e = dict(self._e("entry_aaaa"), merged_from=["st_MAB_B8_1", "st_CAS_F_2"])
        recs = build_records([e])
        merged = {r["record_id"]: r for r in recs if r["status"] == "merged"}
        self.assertEqual(merged["rec_st_MAB_B8_1"]["entry_id"], "entry_aaaa")
        self.assertEqual(merged["rec_st_MAB_B8_1"]["locator"], {"batch": 8})
        self.assertEqual(merged["rec_st_CAS_F_2"]["source_id"], "casalis_esv")

    def test_read_methods(self):
        self.assertEqual(read_method("Paroz 1946, re-read from the page image, p.249"), "page_image_reading")
        self.assertEqual(read_method("Jacottet 1906, verb list re-read from the page scan, p.12"), "page_scan_reading")
        self.assertEqual(read_method("Jacottet 1906, reviewed against column OCR"), "ocr_reviewed")
        self.assertEqual(read_method(""), "unrecorded")

    def test_corpus_mapping(self):
        cases = {
            "JW Bible - Gen2 (2:7)": "jw_bible_st", "NKJV": "nkjv", "Casalis p.31 (right)": "casalis_esv",
            "Dictionary Integration - Synthetic": "synthetic_examples", "Manual Entry": "manual_unrecorded",
            "Genesis 29": "bible_unlabelled", "Ps103 (v19103009)": "bible_unlabelled", "": "legacy_unattributed",
        }
        for src, want in cases.items():
            self.assertEqual(corpus_source_id(src), want, src)


if __name__ == "__main__":
    unittest.main()
