# Enrichment Workflow

## Goal

Attach aligned usage evidence to senses in the normalized datasets using local
parallel text sources.

## Primary Command

Dry run:

```bash
make enrich-dry
```

Write mode:

```bash
make enrich-write
```

## Inputs

- `data/lexicon.json`
- `data/corpus.json`
- `data/attestations.json`
- local source files in `sources/bible/`

## Process

1. Load normalized datasets
2. Parse local Sesotho and English source text
3. Match `sesotho_term` values or headword fallbacks
4. Rank candidate verses
5. Write or preview new corpus rows and attestations

## Operator Rules

- Always run a dry run before write mode
- Validate results after bulk enrichment
- Avoid mixing enrichment writes with unrelated historical inject operations in
  the same change set

## Related Files

- `pipeline/enrichment/enricher.py`
- `pipeline/enrichment/review_enrichment_diff.py`
- `tests/enrichment/test_enricher.py`
- `tests/enrichment/test_enricher_e2e.py`
- `docs/workflows/lexicon-enrichment-passes.md` (the ordered P1-P4 lexicon passes)
