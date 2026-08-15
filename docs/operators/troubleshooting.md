# Troubleshooting

## Tests Pass but Docs Feel Wrong

The repo has gone through multiple architecture generations. Treat `README.md`
and `docs/architecture/` as current. Treat archived walkthrough material as
historical context only.

## Enrichment Does Not Find Matches

Check:

- the source HTML files exist in `sources/bible/`
- target senses have `sesotho_term` values or valid headword fallbacks
- stop-term filtering is not removing the only useful match terms

## Lexicon Contains Embedded `usage_example`

Run:

```bash
make normalize-lexicon
```

Then rerun:

```bash
make validate-all
```

## DB-Backed Linguistic Logic Fails

Check:

- `data/pems_core.db` exists
- bootstrap scripts have been run
- the failure is not coming from stale seed data

## Historical Injection Looks Incomplete

Check:

- staged files passed to `inject_historical_entries.py`
- headword collisions causing sense merges
- whether the staged file generated corpus rows and attestations as expected
