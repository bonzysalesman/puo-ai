# Linguistic Layer

## Purpose

The linguistic layer provides normalization and morphology-aware transformations
for Sesotho processing. It is backed by SQLite and applied both directly and as
part of enrichment flows.

## Database

`data/pems_core.db` stores:

- noun class concords
- orthography mappings
- morphological rules
- lexical support tables
- provenance metadata

Bootstrap scripts live in `pipeline/init/`.

## Core Components

### Warden

`pipeline/linguistics/normalize_orthography.py`

Applies orthography mappings from the database and protects sensitive clusters
so normalization does not corrupt already-correct forms.

### Protector

`pipeline/linguistics/protector.py`

Masks immune tokens and protected sequences so later normalization steps avoid
damaging exceptions or borrowed forms.

### Agreement Engine

`pipeline/linguistics/agreement.py`

Applies concord and agreement corrections across possessive and adjective-like
patterns.

### Morphological Architect

`pipeline/linguistics/architect.py`

Applies mutation rules, especially nasal-context transformations that depend on
noun class and phonological shape.

## Operational Use

The enrichment pipeline can run source text through a linguistic pass before
writing evidence. The effective sequence is:

1. protect exceptions
2. apply orthography mappings
3. apply agreement logic
4. restore protected material

## Planned Refactor

This subsystem is now consolidated under `pipeline/linguistics/`.
