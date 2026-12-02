import json
import tempfile
import unittest
from pathlib import Path

from inject_historical_entries import inject_staged_entries_split
from split_homographs import SPLITS, foreign_senses, pending_sources, spelling_only_merges, split_entry

DATA = Path(__file__).resolve().parents[2] / "data"


def entry(eid, st, senses, pos="noun"):
    return {"entry_id": eid, "headword_english": "", "pos": [{"tag": pos, "full": pos.capitalize()}],
            "headword_sesotho": [{"orthographic": st}], "syllables": [st],
            "morphology": {"root": st, "noun_class": "15"},
            "senses": [{"sense_id": sid, "definition_en": d, "sesotho_term": [st]} for sid, d in senses]}


class SplitTests(unittest.TestCase):
    def test_moves_foreign_senses_back_into_rebuilt_entries(self):
        host = entry("st_JAC_h", "hoba", [("st_JAC_h_s1", "conj., that"),
                                          ("st_MAB_a_s1", "t., to smear"), ("st_MAB_b_s1", "n., to hum")])
        staged = {"st_MAB_a": entry("st_MAB_a", "Hoba", [], "verb"), "st_MAB_b": entry("st_MAB_b", "Hoba", [], "verb")}
        lex, new = split_entry([host, entry("x", "y", [("x.1", "z")])], "st_JAC_h",
                               dict(pos="conj.", noun_class="unknown"), staged)
        self.assertEqual(new, ["st_MAB_a", "st_MAB_b"])
        self.assertEqual([e["entry_id"] for e in lex], ["st_JAC_h", "st_MAB_a", "st_MAB_b", "x"])
        self.assertEqual([s["sense_id"] for s in lex[0]["senses"]], ["st_JAC_h_s1"])
        self.assertEqual([p["tag"] for p in lex[0]["pos"]], ["conjunction"])
        self.assertEqual(lex[0]["morphology"]["noun_class"], "unknown")
        self.assertEqual(lex[1]["senses"][0]["sense_id"], "st_MAB_a_s1")  # attestations still resolve
        self.assertEqual(lex[1]["pos"][0]["features"], ["transitive"])
        self.assertEqual(lex[2]["pos"][0]["features"], ["intransitive"])

    def test_dotted_sense_ids_are_own(self):
        self.assertEqual(foreign_senses(entry("st_EX_1", "a", [("st_EX_1.act_01", "x")])), [])

    def test_refuses_without_staged_source(self):
        host = entry("st_JAC_h", "hoba", [("st_JAC_h_s1", "that"), ("st_MAB_a_s1", "t., to smear")])
        with self.assertRaises(ValueError):
            split_entry([host], "st_JAC_h", dict(pos="conj.", noun_class="unknown"), {})

    def test_partial_split_keeps_same_word_senses(self):
        host = entry("st_JAC_h", "hae", [("st_JAC_h_s1", "adv, at home"),
                                         ("st_MAB_a_s1", "home, residence"), ("st_MAB_b_s1", "his, her")])
        staged = {"st_MAB_a": entry("st_MAB_a", "Hae", [], "noun"), "st_MAB_b": entry("st_MAB_b", "Hae", [], "pronoun"),
                  "st_JAC_h": entry("st_JAC_h", "hae", [], "adverb")}
        lex, new = split_entry([host], "st_JAC_h", dict(split=["st_MAB_b"]), staged)
        self.assertEqual(new, ["st_MAB_b"])
        self.assertEqual([s["sense_id"] for s in lex[0]["senses"]], ["st_JAC_h_s1", "st_MAB_a_s1"])
        self.assertEqual(sorted(p["tag"] for p in lex[0]["pos"]), ["adverb", "noun"])  # staged POS of what stays
        with self.assertRaises(ValueError):
            split_entry(lex, "st_JAC_h", dict(split=["st_MAB_zzz"]), staged)

    def test_committed_lexicon_is_split_and_reviewed(self):
        lexicon = json.loads((DATA / "lexicon.json").read_text(encoding="utf-8"))
        lex = {e["entry_id"]: e for e in lexicon}
        removed = {e["entry_id"] for e in json.loads((DATA / "lexicon.removed.json").read_text(encoding="utf-8"))}
        for host_id, spec in SPLITS.items():
            if host_id in removed:  # e.g. hoa, a fragment of Ha recorded as removed after its split
                self.assertNotIn(host_id, lex)
                continue
            self.assertEqual(pending_sources(lex[host_id], spec), set(), host_id)
        self.assertEqual(lex["st_MAB_B12_cd53154d"]["senses"][0]["definition_en"], "to smear, to besmear.")
        self.assertEqual(spelling_only_merges(lexicon), [])


class RecoveredEntriesTests(unittest.TestCase):
    def test_recovered_homographs_are_in_the_lexicon(self):
        staged = json.loads((DATA.parent / "historical/staged/staged_recovered_homographs.json").read_text(encoding="utf-8"))
        lex = {e["entry_id"]: e for e in json.loads((DATA / "lexicon.json").read_text(encoding="utf-8"))}
        missing = [e["entry_id"] for e in staged if e["entry_id"] not in lex]
        self.assertEqual(missing, [])
        self.assertEqual(lex["st_PAR_d735f8f2"]["headword_sesotho"][0]["orthographic"], "mosi")


class InjectHomographTests(unittest.TestCase):
    def _inject(self, existing, staged, removed_file=None):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            (tmp / "lexicon.json").write_text(json.dumps(existing), encoding="utf-8")
            for name in ("corpus", "attestations"):
                (tmp / f"{name}.json").write_text("[]", encoding="utf-8")
            (tmp / "staged.json").write_text(json.dumps(staged), encoding="utf-8")
            inject_staged_entries_split(*(str(tmp / f"{n}.json") for n in ("lexicon", "corpus", "attestations")),
                                        [str(tmp / "staged.json")], removed_file=removed_file)
            return json.loads((tmp / "lexicon.json").read_text(encoding="utf-8"))

    def test_same_spelling_without_english_becomes_its_own_entry(self):
        existing = [entry("st_JAC_h", "hoba", [("st_JAC_h_s1", "conj., that")])]
        staged = [{"headword_english": [], "pos": ["verb"], "headword_sesotho": {"orthographic": "Hoba"},
                   "senses": [{"sense_id": "s1", "definition": "t., to smear"}]}]
        lex = self._inject(existing, staged)
        self.assertEqual(len(lex), 2)
        self.assertEqual([s["definition_en"] for s in lex[0]["senses"]], ["conj., that"])

    def test_known_entry_ids_are_not_reinjected(self):
        # A repaired entry keeps its ID; its stale staged copy must not come back.
        existing = [entry("st_JAC_h", "lehata", [("st_JAC_h_s1", "liar, deceiver")])]
        staged = [{"entry_id": "st_JAC_h", "headword_english": [], "pos": ["noun"],
                   "headword_sesotho": {"orthographic": "lehata"},
                   "senses": [{"sense_id": "st_JAC_h_s1", "definition": "liar, decei-"}]},
                  {"entry_id": "st_JAC_gone", "headword_english": [], "pos": ["noun"],
                   "headword_sesotho": {"orthographic": "v"}, "senses": [{"definition": "er"}]}]
        with tempfile.TemporaryDirectory() as td:
            removed = Path(td) / "removed.json"
            removed.write_text(json.dumps([{"entry_id": "st_JAC_gone"}]), encoding="utf-8")
            lex = self._inject(existing, staged, removed_file=str(removed))
        self.assertEqual([e["entry_id"] for e in lex], ["st_JAC_h"])
        self.assertEqual(lex[0]["senses"][0]["definition_en"], "liar, deceiver")

    def test_reinject_of_known_definitions_is_skipped(self):
        existing = [entry("st_JAC_h", "hoba", [("st_JAC_h_s1", "conj., that")]),
                    entry("st_MAB_a", "Hoba", [("st_MAB_a_s1", "t., to smear")], "verb")]
        staged = [{"headword_english": [], "pos": ["verb"], "headword_sesotho": {"orthographic": "Hoba"},
                   "senses": [{"sense_id": "s1", "definition": "t., to smear"}]}]
        self.assertEqual(len(self._inject(existing, staged)), 2)


if __name__ == "__main__":
    unittest.main()
