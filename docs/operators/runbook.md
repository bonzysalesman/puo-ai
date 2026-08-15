# Operator Runbook

## Daily Commands

Run tests:

```bash
make test
```

Validate core datasets:

```bash
make validate-all
```

Preview enrichment:

```bash
make enrich-dry
```

Rebuild compatibility view:

```bash
make join-view
```

Inject staged historical entries:

```bash
make inject-historical
```

## Recommended Order

1. `make test`
2. `make validate-all`
3. run the intended workflow
4. rerun validation

## Working Assumptions

- `data/lexicon.json` is authoritative
- generated compatibility views can be rebuilt
- historical staging output should be injected, not hand-merged
