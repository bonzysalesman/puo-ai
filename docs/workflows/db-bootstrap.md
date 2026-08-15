# DB Bootstrap

## Goal

Create and seed the SQLite support database used by the linguistic layer.

## Primary Command

```bash
make init-db
```

## What It Builds

The bootstrap sequence initializes `data/pems_core.db` and seeds:

- orthography mappings
- exception tables
- adjective-related data
- morphology rules
- noun class lexicon data

## Files

- `pipeline/init/pems_init_db.py`
- `pipeline/init/seed_orthography.py`
- `pipeline/init/seed_exceptions.py`
- `pipeline/init/seed_adjectives.py`
- `pipeline/init/seed_morphology.py`
- `pipeline/init/seed_noun_lexicon.py`

## Operator Rules

- Reinitialize intentionally; do not overwrite a useful local DB casually
- Keep seed data changes separate from dataset changes where possible
