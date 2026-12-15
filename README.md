# PUO-AI

PUO-AI is a Sesotho lexical data pipeline. It maintains a normalized lexicon,
parallel corpus, and attestation layer, then enriches and extends those
datasets from local Bible corpora and historical dictionary sources.

## Scope

The repo currently supports four primary subsystems:

- **Enhanced OCR Stack** in `pipeline/ocr/` with multi-engine support (Tesseract + Surya OCR)
- **Split-dataset enrichment** in `pipeline/enrichment/` with Sesotho linguistic optimization  
- **Historical OCR and staging workflows** in `pipeline/historical/` and `pipeline/ocr/`
- **Linguistic normalization** backed by `data/pems_core.db` in `pipeline/linguistics/`

The source of truth is the split architecture in `data/`, not the older
embedded `dictionary.json` model.

## Requirements

- Python 3.10+
- `pip`

Install dependencies:

```bash
python3 -m pip install -r requirements.txt
```

For the OCR stack (Surya, torch), also run `make install-ocr`.

## Core Commands

Run the full test suite:

```bash
make test
```

Validate split datasets and schema assumptions:

```bash
make validate-all
```

Dry-run split-dataset enrichment:

```bash
make enrich-dry
```

Rebuild the joined compatibility view:

```bash
make join-view
```

Inject staged historical entries:

```bash
make inject-historical
```

**Enhanced OCR Processing:**

Test OCR capabilities:

```bash
make test-enhanced-ocr
```

Process historical documents with enhanced OCR:

```bash
make ocr-casalis-batch
```

Apply Sesotho linguistic enhancements:

```bash
make ocr-enhance-sesotho  
```

Run full OCR enhancement pipeline:

```bash
make ocr-full-pipeline
```

## Data Model

- `data/lexicon.json`: headwords, senses, and lexical metadata
- `data/corpus.json`: source-aligned Sesotho and English text rows
- `data/attestations.json`: links from senses to corpus rows
- `data/dictionary.joined.json`: generated compatibility view

Legacy files remain in `data/legacy/`.

## Repo Guides

- `docs/architecture/overview.md`
- `docs/architecture/data-model.md`
- `docs/architecture/linguistic-layer.md`
- `docs/architecture/historical-ingest.md`
- `docs/workflows/enrichment.md`
- `docs/workflows/lexicon-enrichment-passes.md`
- `docs/workflows/dataset-maintenance.md`
- `docs/operators/runbook.md`

The lexicography wiki remains in `docs/wiki/`.

## Notes

- Use `--dry-run` before writing enrichment output.
- Historical staging workflows now live under `pipeline/historical/`.
