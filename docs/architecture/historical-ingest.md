# Historical Ingest

## Purpose

Historical ingest workflows convert scanned or OCR-derived source material into
staged lexical data that can be merged into the normalized datasets.

## Main Stages

### 1. Source Capture

Historical PDFs and page images are stored under `sources/` and `historical/`.

### 2. OCR and Extraction

`pipeline/ocr/` contains extraction and page-processing utilities for historical
documents.

### 3. Staging and Cleanup

`pipeline/historical/` contains corpus-specific scripts for:

- cleanup
- schema shaping
- part-of-speech migration
- deduplication
- staging into inject-ready JSON

### 4. Injection

`pipeline/export/inject_historical_entries.py` injects staged entries into:

- `data/lexicon.json`
- `data/corpus.json`
- `data/attestations.json`

## Working Principle

Historical inputs should be staged first, validated second, and only then
merged into the main split datasets. Direct manual edits to the source-of-truth
JSON files should be avoided when a staging path exists.

## Planned Refactor

The historical workflow scripts now live under `pipeline/historical/`.
