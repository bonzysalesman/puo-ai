# Historical Staging Workflow

## Goal

Convert raw historical source material into staged lexical JSON that can be
injected into the normalized datasets safely.

## Typical Flow

1. Extract or OCR source material
2. Clean source-specific noise
3. Normalize fields into staging shape
4. Audit staged output
5. Inject into split datasets

## Working Directories

- `pipeline/ocr/`
- `pipeline/historical/`
- `historical/`
- `reports/`

## Injection Command

```bash
make inject-historical
```

## Safe Practice

- Keep raw source artifacts separate from staged JSON
- Preserve corpus-specific staging scripts rather than forcing one generic
  cleanup path too early
- Validate staged files before injection
- Inject in small batches when a source is still noisy

## Corpus-Specific Lessons

- [Casalis staging lessons](casalis-staging-lessons.md) — unique IDs, exact
  merge keys, and why a headword is the whole phrase, not its first token.

