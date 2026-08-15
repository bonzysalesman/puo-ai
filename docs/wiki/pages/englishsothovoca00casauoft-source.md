---
title: "English–Sesuto Vocabulary (Casalis) — source notes"
tags: [sesotho, casalis, source]
last-updated: 2026-05-04
sources: ["/sources/pdfs/englishsothovoca00casauoft.pdf"]
---

## Overview

Notes from ingesting pages 1–5 of the scanned Casalis English–Sesuto Vocabulary (englishsothovoca00casauoft.pdf).

## Source metadata
- File: /sources/pdfs/englishsothovoca00casauoft.pdf
- Pages read: 1–5
- Total PDF pages: 352

## Extract summary (samples)
- Page 1: "GLFSH-SESUTO ... VOCABULARY"
- Page 3: "Presented to the LIBRARY of the UNIVERSITY OF TORONTO by PROF. A. GLEASON"
- Page 4: "Digitized by the Internet Archive in 2007"
- Page 5: "ENGLISH-SESUTO VOCABULARY MoRijA Sesuto Book Depot MoRijA. Basutoi.and"

## Observations
- The PDF is a scanned book with two-column layout; content on pages 1–5 is front-matter (title, provenance, digitization notes).
- PyPDF2 text extraction recovered limited header/footer text; main dictionary headwords begin after these pages.
- OCR artifacts present (capitalization, spacing, stray characters).

## Next steps
1. Run the historical_pdf_extraction pipeline (_agents/skills/historical_pdf_extraction/) to OCR and split columns for dictionary pages.
2. Extract headwords from page ranges where the dictionary entries start (suggest pages 10–30 for first batch).
3. Ingest extracted entries into docs/wiki/pages/ as lemma pages or into a staging JSON for programmatic injection.

---

Generated automatically: ingest pages 1–5. Confirm next action: run pipeline on pages 10–30, or extract further pages.
