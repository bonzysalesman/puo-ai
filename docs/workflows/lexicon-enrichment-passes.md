# Lexicon Enrichment Passes

## Goal

Raise usage-example and thesaurus coverage on `data/lexicon.json` using
evidence already present in the repo: the aligned corpus, the curated
thesaurus seed, and the lexicon's own headwords. Nothing is generated from a
model, and no value is invented to fill a gap.

## Contract

Every pass follows the same rules:

- Dry run by default; writes only with `--write`.
- Re-running a pass against already-enriched data reports **0 changes**.
  A non-zero count means either a new input or a regression.
- Each pass preserves existing values and only appends.
- `make validate-all` must pass after every write (17 tests).

Run them in the order below. The order matters: a later pass can make an
earlier one applicable again (corpus variants let the example matcher fire on
entries it previously could not reach).

| Pass | Script | Writes |
| --- | --- | --- |
| P1 | `pipeline/enrichment/add_corpus_examples.py` | `senses[].example`, `senses[].example_sesotho` |
| P1b | `pipeline/enrichment/add_corpus_examples_by_gloss.py` | `senses[].example` |
| P2 | `pipeline/enrichment/add_corpus_variants.py` | `headword_sesotho[]` spellings |
| P3 | `pipeline/enrichment/expand_thesaurus_corpus.py` | `thesaurus.synonyms_st` |
| P4 | `pipeline/enrichment/expand_antonyms.py` | `thesaurus.antonyms_st` |

## P1: Corpus examples

Matches an entry to a corpus row when the row's Sesotho text contains the
entry's headword or sense term as a contiguous token phrase. Single-token
phrases must be at least five characters, multi-token phrases at least five
meaningful characters, and stopwords do not count towards that length. The
best-scoring row supplies both `example` (English) and `example_sesotho`
(Sesotho).

Guards: headwords carrying OCR debris are never used for matching, entries
whose only headwords are debris are skipped, and the corpus English must be a
sentence rather than a glossary term such as `Fiber-optics`.

## P1b: Corpus examples with gloss agreement

Some entries never match on Sesotho alone because their headword does not
occur verbatim. For those, matching requires **two-sided evidence**: the row
must contain the entry's Sesotho form (locative `-ng` variants allowed) *and*
at least one content word from the entry's English gloss. Words appearing in
more than 5% of the corpus are ignored so that matches rest on distinctive
meaning rather than on `god` or `people`.

Deriving an example from `definition_en` was considered and rejected: the
example-less entries are historical OCR records whose definitions are
themselves damaged (`a dumb`, `the rites of initia-`), so a derived example
would only copy the corruption.

## Rejected examples

`pipeline/enrichment/rejected_corpus_examples.tsv` lists entries whose best
corpus match shows another meaning (`e khōlō` "great" under *Much*). P1 and
P1b skip them. After a batch of re-reads, review the new matches before
writing them, and add the poor ones to that file.

An example the Sesotho reader supplies instead carries `example_source` (see
*Overcast*); the passes never replace an existing Sesotho example.

## P2: Corpus variants

Adds the spellings the corpus actually uses to `headword_sesotho` so that a
word is discoverable in the form it appears in running text. Rules cover tone
and diacritic differences, locative `-ng`, `li-/di-/me-` plurals, and final
`-a/-e` variation.

`pipeline/enrichment/rejected_corpus_variants.tsv` lists forms a reviewer ruled
out for an entry (`eea` under *On!*, which matches only part of `e-éa pele`).
P2 skips them.

This pass is what makes P1 applicable to a further set of entries, which is why
P1 is re-run after P2 rather than only once.

## P3: Sesotho synonyms

Adds `thesaurus.synonyms_st` from corpus attestation. A term qualifies when it
is glossed for the same English headword elsewhere in the lexicon **and** it has
corpus support (at least two verses, or one verse plus two lexicon entries).

The pass also prunes self-referential and repeated values, which is validation
rather than enrichment. Final state: 737 entries, 823 values, no self-synonyms,
no duplicates.

`thesaurus.synonyms_en` is deliberately **not** expanded or pruned. Only 68.4%
of its 6,135 values share a Sesotho headword with their target, and cluster
expansion conflates homonyms: `ho tsoela` is both "advance" and "expectorate",
so expansion would produce `Advance -> Expectorate`. Fixing that needs a
reviewed seed list, not a heuristic.

## P4: Sesotho antonyms

Only 45 entries carried `antonyms_st`, seeded from their English
`antonyms_en`. Two data-internal rules extend that without importing new
pairs:

1. **Pair mirroring** - when `antonyms_en` names another entry (`Arise` ->
   `Cease`), each side's Sesotho forms are added to the other's `antonyms_st`.
2. **Synonym inheritance** - entries sharing a whole Sesotho headword inherit
   the seed entry's antonyms.

Guards: a value must contain a content word that actually occurs in the corpus
(tone marks folded), so OCR debris such as `ho buln` is rejected; donors with
mixed or damaged headwords are skipped; and a value is never added when it is
the entry's own headword, sense term or synonym. At most three values are added
per entry.

**Convergence rule.** A donor must carry both `antonyms_en` and `antonyms_st`.
Derived values never carry `antonyms_en`, so they cannot donate on a later run.
An earlier version used "whatever had antonyms at start of run" as the donor
set; that cascaded (`moea` -> `mothō` -> every "spirit/soul" homonym) and never
converged.

Final state: 82 entries, 98 values, no self-antonyms, no duplicates.

## Residual gap

2,923 entries still have no example (87.4% coverage). They are:

- all with an empty `headword_english`, so no template or gloss lookup applies;
- 2,883 historical OCR records (1,151 Mabille, 971 Paroz, 761 Jacottet);
- 910 with a definition that starts like a clean English gloss, but a damaged
  body (run-on OCR, derived forms, page furniture);
- 27 with an attestation, all of which point at function words (`e`, `ha`,
  `ke`, `le`, `hore`) or generic nouns (`motho`), so attaching them would add
  noise rather than evidence.

There is no remaining principled source for these. Filling them requires
hand-authoring against the page images.

## Related Files

- `pipeline/enrichment/add_corpus_examples.py`
- `pipeline/enrichment/add_corpus_examples_by_gloss.py`
- `pipeline/enrichment/add_corpus_variants.py`
- `pipeline/enrichment/expand_thesaurus_corpus.py`
- `pipeline/enrichment/expand_antonyms.py`
- `docs/workflows/enrichment.md` (corpus-row enrichment, `enricher.py`)
- `docs/architecture/data-model.md`
