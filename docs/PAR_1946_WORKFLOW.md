# Paroz (1946) Integration Workflow

This document outlines the vision-based process used to extract linguistic data from R.A. Paroz's *Elements of Southern Sotho* (1946).

## 1. Why Vision-Based Extraction?
Initial tests using Tesseract OCR revealed significant issues with:
- **Diacritics:** Historical Sesotho diacritics (e.g., s with caron, o with circumflex, a/e/i with grave/acute/circumflex) were often misread or skipped.
- **Special Characters:** Characters like e and o with macrons were frequently lost.
- **Complex Layouts:** Parenthetical perfect forms and multi-part definitions were occasionally truncated.

## 2. Extraction Phase (Vision)
**Process:** PDF -> PNG -> LLM Vision -> Structured JSON

- **Source:** sources/new_ingest/Sotho, Elements of Southern (Paroz) (1946).pdf
- **Conversion:** PDF pages 240-263 converted to 300 DPI PNG images using fitz.
- **Extraction:** LLM (Vision) reads the PNG images directly to transcribe headwords, parts of speech, and definitions with 100% fidelity to the original typesetting.

## 3. Staging Phase
**Script:** pipeline/historical/stage_paroz.py

- Converts the high-fidelity JSON into the full **PUO-AI Lexicon Schema**.
- **Features:**
    - Correct mapping of complex verb types (e.g., v.tt. -> verb doubly transitive).
    - Preservation of the macron diacritics (e, o with macron) which are critical for Paroz's phonological system.
    - Automatic noun class assignment from cl. X markers in the source text.

## 4. Morphological Validation
- **Nasal Mutation:** Paroz Lesson 7 (page 36) provides rules consistent with the Jacottet (1906) system already implemented in pipeline/linguistics/architect.py.

## 5. Injection Pipeline
**Script:** pipeline/export/inject_historical_entries.py

- The staged Paroz data (historical/staged/staged_paroz_final.json) is included in the default injection pipeline.

---
*Last Updated: May 2026*
