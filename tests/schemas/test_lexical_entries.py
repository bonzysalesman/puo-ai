"""Phase 3: one lexical entry per Sesotho word, lemma = stem."""

import json
import unittest
from pathlib import Path

from build_lexical_entries import apply_decisions, build, fold, group_units, lemma_of, link_equivalents
from build_source_records import model_sense_ids

try:
    from jsonschema import Draft202012Validator
except ImportError:  # pragma: no cover
    Draft202012Validator = None

ROOT = Path(__file__).resolve().parents[2]


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class CommittedLexicalEntriesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lexicon = _load("data/lexicon.json")
        cls.records = _load("data/source_records.json")
        cls.equivalents = _load("data/equivalents.json")
        cls.entries = _load("data/lexical_entries.json")
        cls.queue = _load("data/review_queue.json")
        cls.links = _load("data/equivalent_links.json")
        cls.decisions = _load("data/review_decisions.json")["decisions"]
        cls.units, *_ = build(cls.lexicon, cls.records, cls.equivalents, cls.decisions)

    @unittest.skipIf(Draft202012Validator is None, "jsonschema is not installed")
    def test_schema(self):
        errors = list(Draft202012Validator(_load("schemas/lexical_entries.schema.json")).iter_errors(self.entries))
        self.assertEqual(errors, [], [e.message for e in errors[:5]])

    def test_committed_files_are_current(self):
        _, entries, queue, links = build(self.lexicon, self.records, self.equivalents, self.decisions)
        self.assertEqual(self.entries, entries, "lexical_entries.json is stale; run `make source-records`")
        self.assertEqual(self.queue, queue, "review_queue.json is stale; run `make source-records`")
        self.assertEqual(self.links, links, "equivalent_links.json is stale; run `make source-records`")

    def test_every_unit_lands_in_one_entry_or_the_queue(self):
        placed = {}
        for e in self.entries:
            for eid in e["from_entries"]:
                self.assertNotIn(eid, placed, f"{eid} is in two lexical entries")
                placed[eid] = e["lexical_entry_id"]
        queued = {q["entry_id"] for q in self.queue}
        missing = [u["entry_id"] for u in self.units if u["entry_id"] not in placed and u["entry_id"] not in queued]
        self.assertEqual(missing, [], f"{len(missing)} records neither merged nor queued")
        self.assertEqual(set(placed) & queued, set(), "a record is both merged and queued")

    def test_ids_unique_and_references_resolve(self):
        ids = [e["lexical_entry_id"] for e in self.entries]
        self.assertEqual(len(ids), len(set(ids)))
        recs = {r["record_id"] for r in self.records}
        senses = {s["sense_id"] for e in self.lexicon for s in e["senses"]}
        for e in self.entries:
            self.assertTrue(set(e["record_ids"]) <= recs, e["lexical_entry_id"])
            self.assertTrue(set(e["sense_ids"]) <= senses, e["lexical_entry_id"])
        known = set(ids)
        for q in self.queue:
            self.assertTrue(set(q.get("candidates", [])) <= known)
        for l in self.links:
            self.assertTrue(set(l["lexical_entry_ids"]) <= known)

    def test_draft_only_entries_are_not_attested(self):
        for e in self.entries:
            if e["source_ids"] == ["gemini_conversation"]:
                self.assertEqual(e["status"], "draft_unconfirmed", e["lexical_entry_id"])
            if "gemini_conversation" in e["source_ids"]:
                self.assertIn("unconfirmed_sense_ids", e)


    def test_model_senses_are_unconfirmed(self):
        # In a mixed entry the model's senses still reach an entry or the queue.
        unconfirmed = {s for e in self.entries for s in e.get("unconfirmed_sense_ids", [])}
        queued = {q["entry_id"] for q in self.queue}
        missing = [s for e in self.lexicon if e["entry_id"] not in queued
                   for s in model_sense_ids(e) if s not in unconfirmed]
        self.assertEqual(missing, [])


class LinkRuleTests(unittest.TestCase):
    ENTRIES = [{"lexical_entry_id": "le_moon", "lemma_key": "khoeli", "pos": "noun"},
               {"lexical_entry_id": "le_hold", "lemma_key": "-tšoara", "pos": "verb"}]

    def _q(self, text, kind, **extra):
        return {"equivalent_id": "eq_1", "entry_id": "m", "st_text": text, "st_kind": kind, **extra}

    def test_confirmed_modern_spelling_finds_the_entry(self):
        modern = {"m": {"khueli": "khoeli", "tšuara": "tšoara"}}
        word = self._q("khueli", "word")
        self.assertEqual(link_equivalents([word], self.ENTRIES), [])
        link, = link_equivalents([word], self.ENTRIES, modern)
        self.assertEqual((link["lexical_entry_ids"], link["modern_spelling"]), (["le_moon"], "khoeli"))
        verb = self._q("ho tšuara", "infinitive", stem_hint="-tšuara")
        link, = link_equivalents([verb], self.ENTRIES, modern)
        self.assertEqual((link["lexical_entry_ids"], link["match"]), (["le_hold"], "stem"))

    def test_printed_spelling_comes_first(self):
        link, = link_equivalents([self._q("khoeli", "word")], self.ENTRIES, {"m": {"khoeli": "x"}})
        self.assertNotIn("modern_spelling", link)


class LemmaRuleTests(unittest.TestCase):
    def test_verbs_reduce_to_the_stem(self):
        self.assertEqual(lemma_of("ho rata", "verb"), ("-rata", "ho rata"))
        self.assertEqual(lemma_of("Rata", "verb"), ("-rata", None))
        self.assertEqual(lemma_of("rata", "verb"), ("-rata", None))

    def test_adjective_stems_keep_their_hyphen(self):
        self.assertEqual(lemma_of("-lelele", "adjective"), ("-lelele", None))

    def test_nouns_keep_their_full_form_for_now(self):
        self.assertEqual(lemma_of("Lehōlimō", "noun"), ("lehōlimō", None))

    def test_fold_drops_tone_but_keeps_caron(self):
        self.assertEqual(fold("phōmōla"), "phomola")
        self.assertEqual(fold("Hôkèla"), "hokela")
        self.assertEqual(fold("tšēla"), "tšela")
        self.assertNotEqual(fold("tšela"), fold("tsela"))


class GroupingRuleTests(unittest.TestCase):
    def _u(self, eid, src, key="-rata", pos="verb", draft=False):
        return {"record_ids": [f"rec_{eid}"], "source_id": src, "draft": draft, "entry_id": eid, "pos": pos,
                "lemma": key, "key": key, "citation": None, "forms": [{"written": key.strip("-"), "spelling": "printed"}],
                "sense_ids": [f"{eid}.s1"]}

    def test_sources_merge(self):
        entries, queue = group_units([self._u("j1", "jacottet_1906"), self._u("p1", "paroz_1946")])
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["source_ids"], ["jacottet_1906", "paroz_1946"])
        self.assertEqual(queue, [])

    def test_draft_alone_stays_unconfirmed_and_joins_when_attested(self):
        alone, _ = group_units([self._u("g1", "gemini_conversation", draft=True)])
        self.assertEqual(alone[0]["status"], "draft_unconfirmed")
        both, _ = group_units([self._u("g1", "gemini_conversation", draft=True), self._u("p1", "paroz_1946")])
        self.assertEqual(both[0]["status"], "attested")
        self.assertEqual(both[0]["unconfirmed_sense_ids"], ["g1.s1"])

    def test_homographs_split_and_others_queue(self):
        entries, queue = group_units([self._u("m1", "mabille_sed"), self._u("m2", "mabille_sed"),
                                      self._u("p1", "paroz_1946")])
        self.assertEqual(sorted(e["homograph"] for e in entries), [1, 2])
        self.assertEqual([(q["entry_id"], q["reason"]) for q in queue], [("p1", "homograph_assignment")])

    def test_draft_with_conflicting_pos_is_queued(self):
        entries, queue = group_units([self._u("p1", "paroz_1946"),
                                      self._u("g1", "gemini_conversation", pos="noun", draft=True)])
        self.assertEqual(len(entries), 1)
        self.assertEqual(queue[0]["reason"], "draft_pos_differs")

    def test_draft_noun_conflicts_with_a_verb_stem(self):
        # Gemini called "ja" (to eat) a noun; the verb's lemma is "-ja".
        entries, queue = group_units([self._u("p1", "paroz_1946", key="-ja"),
                                      self._u("g1", "gemini_conversation", key="ja", pos="noun", draft=True)])
        self.assertEqual([e["lemma"] for e in entries], ["-ja"])
        self.assertEqual([(q["entry_id"], q["reason"], q["attested_pos"]) for q in queue],
                         [("g1", "draft_pos_differs", ["verb"])])


class ReviewDecisionTests(unittest.TestCase):
    def _u(self, eid, src, key="-rata", pos="verb", draft=False, sense=None):
        return {"record_ids": [f"rec_{eid}"], "source_id": src, "draft": draft, "entry_id": eid, "pos": pos,
                "lemma": key, "key": key, "citation": None, "forms": [{"written": key.strip("-"), "spelling": "printed"}],
                "sense_ids": [sense or f"{eid}.s1"]}

    def _setup(self):
        units = [self._u("m1", "mabille_sed"), self._u("m2", "mabille_sed"), self._u("p1", "paroz_1946"),
                 self._u("p2", "paroz_1946"), self._u("g1", "gemini_conversation", pos="noun", draft=True)]
        units.append(self._u("j1", "jacottet_1906", key="-rata"))
        from build_lexical_entries import group_units
        entries, queue = group_units(units)
        return units, entries, queue

    def test_assign_joins_the_named_homograph_and_keeps_numbers(self):
        units, entries, queue = self._setup()
        dec = [{"entry_id": "p1", "decision": "assign", "target_entry_ids": ["m2"]}]
        out, q, problems = apply_decisions(entries, queue, units, dec)
        self.assertEqual(problems, [])
        m2 = next(e for e in out if "m2" in e["from_entries"])
        self.assertIn("p1", m2["from_entries"])
        self.assertNotIn("p1", [x["entry_id"] for x in q])
        self.assertEqual(sorted(e["homograph"] for e in out if e["pos"] == "verb"), [1, 2])

    def test_duplicates_merge_into_one_unnumbered_entry(self):
        units, entries, queue = self._setup()
        dec = [{"entry_id": "p1", "decision": "merge_duplicates", "target_entry_ids": ["m1", "m2"]}]
        out, q, problems = apply_decisions(entries, queue, units, dec)
        verbs = [e for e in out if e["pos"] == "verb"]
        self.assertEqual(len(verbs), 1)
        self.assertEqual(sorted(verbs[0]["from_entries"]), ["m1", "m2", "p1"])
        self.assertNotIn("homograph", verbs[0])

    def test_separate_words_with_one_lemma_become_one_new_numbered_entry(self):
        units, entries, queue = self._setup()
        dec = [{"entry_id": "p1", "decision": "separate"}, {"entry_id": "p2", "decision": "separate"}]
        out, q, problems = apply_decisions(entries, queue, units, dec)
        new = next(e for e in out if "p1" in e["from_entries"])
        self.assertEqual(sorted(new["from_entries"]), ["p1", "p2"])
        self.assertEqual(sorted(e["homograph"] for e in out if e["pos"] == "verb"), [1, 2, 3])

    def test_draft_merged_into_attested_stays_unconfirmed(self):
        units, entries, queue = self._setup()
        dec = [{"entry_id": "g1", "decision": "assign", "target_entry_ids": ["m1"]}]
        out, q, problems = apply_decisions(entries, queue, units, dec)
        m1 = next(e for e in out if "m1" in e["from_entries"])
        self.assertEqual(m1["status"], "attested")
        self.assertEqual(m1["unconfirmed_sense_ids"], ["g1.s1"])

    def test_reader_can_move_an_unqueued_entry(self):
        units = [self._u("m1", "mabille_sed", key="hobane"), self._u("m2", "mabille_sed", key="hoba, hobane")]
        entries, queue = group_units(units)
        dec = {"entry_id": "m2", "decision": "assign", "target_entry_ids": ["m1"]}
        _, _, problems = apply_decisions([dict(e) for e in entries], queue, units, [dec])
        self.assertEqual(problems, [{"entry_id": "m2", "problem": "not_in_queue"}])
        out, _, problems = apply_decisions([dict(e) for e in entries], queue, units,
                                           [dict(dec, queue_reason="reader_request")])
        self.assertEqual(problems, [])
        self.assertEqual([(e["lemma"], e["from_entries"]) for e in out], [("hobane", ["m1", "m2"])])

    def test_both_units_of_one_entry_move_together(self):
        # An entry with a reader's meaning and the model's gives two units.
        units = [self._u("m1", "mabille_sed"), self._u("m2", "mabille_sed"),
                 self._u("g1", "sesotho_reader", sense="g1.reader_1"),
                 self._u("g1", "gemini_conversation", draft=True, sense="g1.s1")]
        entries, queue = group_units(units)
        for dec in ({"decision": "separate"}, {"decision": "assign", "target_entry_ids": ["m1"]}):
            out, q, problems = apply_decisions([dict(e) for e in entries], queue, units, [{"entry_id": "g1", **dec}])
            e = next(e for e in out if "g1" in e["from_entries"])
            self.assertLessEqual({"g1.reader_1", "g1.s1"}, set(e["sense_ids"]))
            self.assertEqual((e["unconfirmed_sense_ids"], e["status"], q, problems), (["g1.s1"], "attested", [], []))

    def test_undecided_stays_queued_and_bad_targets_are_reported(self):
        units, entries, queue = self._setup()
        dec = [{"entry_id": "p1", "decision": "undecided"},
               {"entry_id": "p2", "decision": "assign", "target_entry_ids": ["nope"]}]
        out, q, problems = apply_decisions(entries, queue, units, dec)
        self.assertIn("p1", [x["entry_id"] for x in q])
        self.assertEqual(problems, [{"entry_id": "p2", "problem": "target_missing"}])

    def test_committed_decisions_are_valid_and_all_apply(self):
        doc = _load("data/review_decisions.json")
        if Draft202012Validator is not None:
            errors = list(Draft202012Validator(_load("schemas/review_decisions.schema.json")).iter_errors(doc))
            self.assertEqual(errors, [], [e.message for e in errors[:5]])
        # build() raises if any committed decision cannot be applied
        build(_load("data/lexicon.json"), _load("data/source_records.json"),
              _load("data/equivalents.json"), doc["decisions"])


if __name__ == "__main__":
    unittest.main()
