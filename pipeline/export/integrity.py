"""Referential-integrity helpers for the split datasets.

Invariants:
  * entry_id is unique across the lexicon
  * sense_id is unique across the lexicon (not just within an entry)
  * every attestation's sense_id and corpus_id resolve
"""
import collections
from typing import Dict, Iterable, List, Set


def make_unique_sense_id(entry_id: str, sense_id: str, taken: Set[str]) -> str:
    """Qualify a sense_id with its entry_id so it is globally unique.

    `taken` is updated with the returned id.
    """
    local = sense_id.split(".", 1)[1] if "." in sense_id else sense_id
    base = f"{entry_id}.{local}" if local else f"{entry_id}.sense"
    candidate, n = base, 2
    while candidate in taken:
        candidate = f"{base}_{n}"
        n += 1
    taken.add(candidate)
    return candidate


def check_integrity(
    lexicon: Iterable[Dict], corpus: Iterable[Dict], attestations: Iterable[Dict]
) -> Dict[str, List[str]]:
    """Return a dict of problem-kind -> offending ids (empty lists when clean)."""
    lexicon, corpus, attestations = list(lexicon), list(corpus), list(attestations)
    entry_ids = collections.Counter(e.get("entry_id") for e in lexicon)
    sense_ids = collections.Counter(
        s.get("sense_id") for e in lexicon for s in e.get("senses", [])
    )
    corpus_ids = collections.Counter(c.get("corpus_id") for c in corpus)
    att_ids = collections.Counter(a.get("attestation_id") for a in attestations)
    return {
        "duplicate_entry_ids": sorted(str(k) for k, v in entry_ids.items() if v > 1),
        "duplicate_sense_ids": sorted(str(k) for k, v in sense_ids.items() if v > 1),
        "duplicate_corpus_ids": sorted(str(k) for k, v in corpus_ids.items() if v > 1),
        "duplicate_attestation_ids": sorted(
            str(k) for k, v in att_ids.items() if v > 1
        ),
        "dangling_sense_refs": sorted(
            a.get("attestation_id") for a in attestations
            if a.get("sense_id") not in sense_ids
        ),
        "dangling_corpus_refs": sorted(
            a.get("attestation_id") for a in attestations
            if a.get("corpus_id") not in corpus_ids
        ),
    }
