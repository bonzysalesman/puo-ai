# Architecture Overview

## Purpose

PUO-AI is organized around a normalized Sesotho lexicon pipeline. The repo is
not a web app or service; it is an operator-driven data and enrichment system.

## Supported Subsystems

### 1. Split-Dataset Enrichment

Files in `pipeline/enrichment/` attach aligned usage evidence to lexical senses
using local source corpora. This is the primary operational pipeline for
dictionary enrichment.

### 2. Export and Dataset Shaping

Files in `pipeline/export/` split legacy structures into normalized datasets,
rebuild compatibility views, generate word lists, and inject staged historical
entries.

### 3. Historical Ingest

Files in `pipeline/ocr/` and `pipeline/historical/` support OCR extraction,
cleanup, staging, and later injection of historical dictionaries and teaching
materials.

### 4. Linguistic Normalization

Files in `pipeline/linguistics/` and `pipeline/init/` implement
orthography mapping, agreement handling, and phonological mutation backed by
`data/pems_core.db`.

## Current Runtime Shape

The repo still reflects more than one generation of workflow. The active
runtime path is:

1. Maintain normalized datasets in `data/`
2. Use `pipeline/enrichment/` to attach evidence
3. Use `pipeline/export/` to inject and reshape data
4. Use `pipeline/init/` and `pipeline/linguistics/` for
   linguistically aware normalization

## Planned Structural Direction

The intended target structure is:

- `pipeline/enrichment/`
- `pipeline/export/`
- `pipeline/historical/`
- `pipeline/linguistics/`
- `pipeline/init/`

That reorganization is now in place for the primary package layout. Additional
cleanup may still be needed for older scripts and docs.
