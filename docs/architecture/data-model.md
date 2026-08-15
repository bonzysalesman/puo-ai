# Data Model

## Source of Truth

PUO-AI uses a normalized split-dataset model. The source of truth is the set of
JSON datasets in `data/`, not an embedded dictionary document.

## Primary Datasets

### `data/lexicon.json`

Stores lexical entries, headwords, senses, and lexical metadata.

Typical contents:

- `entry_id`
- `headword_english`
- `headword_sesotho`
- `pos`
- `syllables`
- `morphology`
- `thesaurus`
- `senses`

This file should not be used to store embedded `usage_example` values in the
normalized architecture.

### `data/corpus.json`

Stores aligned source texts used as evidence for lexical senses.

Typical contents:

- `corpus_id`
- `source`
- `ref`
- `sesotho_text`
- `english_text`

### `data/attestations.json`

Stores the many-to-many linkage layer between senses and corpus rows.

Typical contents:

- `attestation_id`
- `sense_id`
- `corpus_id`
- ranking or scoring metadata when present

### `data/dictionary.joined.json`

Generated compatibility view for downstream tools that still expect a
dictionary-style structure with embedded usage material.

## Legacy Data

Legacy dictionary artifacts are stored under `data/legacy/`. They may still be
used as migration inputs, but they are not the operational source of truth.

## Invariants

- `lexicon.json` is the authoritative lexical dataset
- `corpus.json` stores the reusable evidence rows
- `attestations.json` stores the linkage layer
- `dictionary.joined.json` is generated, not edited manually
