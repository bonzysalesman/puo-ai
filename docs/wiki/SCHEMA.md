# SCHEMA for PUO-AI LLM Wiki (Sesotho Lexicography)

This schema documents conventions for the Karpathy-style LLM wiki in this repo.

## Purpose
Provide consistent, machine- and human-friendly markdown pages for Sesotho lexicography topics and entries.

## File layout and naming
- Location: docs/wiki/
- Pages: docs/wiki/pages/<topic-kebab-case>.md
- Sources: docs/wiki/sources/ (store raw source files; don't duplicate large JSON dumps)

File names should be lower-case kebab-case. Example: `etymology-semula.md`.

## Frontmatter
Each page SHOULD begin with YAML frontmatter (triple-dashed block) containing:

---
title: "Canonical Title"
tags: [sesotho, etymology]
last-updated: 2026-05-04
sources: ["/docs/wiki/sources/casalis-pages-1-5.pdf"]
---

Fields:
- title: human-readable title
- tags: list of tags from the controlled vocabulary
- last-updated: ISO date
- sources: list of source file paths or URLs

## Section conventions
Recommended sections (not mandatory):
- Overview: concise description and definition
- Orthography: orthographic notes and variants
- Morphology: morphological behavior (affixes, stems)
- Phonology: pronunciation notes, tone if applicable
- Usage / Examples: example sentences with translations and references
- Etymology: known origins and cognates
- Cross-references: related pages (link using relative paths)
- Notes: any editorial or LLM provenance notes

## Tag vocabulary (suggested)
- sesotho
- etymology
- casalis
- mabille
- orthography
- morphology
- phonology
- biblical
- corpus
- lemma

## Indexing and status
- index.md at wiki root lists pages and status (draft / reviewed / curated)
- log.md records ingestions and automated changes

## Workflow notes
- Add sources to docs/wiki/sources/ (one source per ingestion run)
- Ingest one source at a time; record the action in log.md
- For bulk lexicon data, reference lexicon.json rather than duplicating entries

## Example frontmatter and filename
Filename: pages/sema-lemma.md
Frontmatter includes title, tags, last-updated, sources.

