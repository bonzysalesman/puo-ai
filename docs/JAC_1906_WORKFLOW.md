# Jacottet (1906) Integration Workflow

This document outlines the process used to extract, stage, and inject linguistic data from Edouard Jacottet's *A Practical Method to Learn Sesuto* (1906).

## 1. Extraction Phase
**Script:** \`pipeline/historical/extract_jacottet_vocab.py\`

- **Source:** \`sources/new_ingest/Edouard_Jacottet_A_Practical_Method_to_Learn_Sesuto.pdf\`
- **Page Mapping:** PDF Offset = +17 (e.g., Book page 198 is PDF page 215).
- **Layout Handling:**
    - Uses PyMuPDF (\`fitz\`) to extract individual word coordinates.
    - Split two-column layout at \`SPLIT_X = 158\`.
    - Implements a **9px running y-window** for row grouping to handle baseline variation in the 1906 typeset.
- **Parsing Logic:**
    - **Nouns:** Handles class markers in parentheses, plurals, and feminine forms.
    - **Verbs:** Extracts stem, perfect form, transitivity, and species.
    - **Grammar Words:** Captures adverbs, prepositions, conjunctions, and interjections.

## 2. Staging Phase
**Script:** \`pipeline/historical/stage_jacottet.py\`

- Converts flat JSON into the full **PUO-AI Lexicon Schema**.
- **Key Enhancements:**
    - Populates \`morphology.feminine\` field (unique to this source).
    - Maps Jacottet POS tags to normalized schema tags (e.g., \`adj.\` -> \`adjective\`).
    - Generates stable \`entry_id\` hashes based on headword and definition.

## 3. Corpus Extraction
**Script:** \`pipeline/historical/extract_jacottet_exercises.py\`
**Staging:** \`pipeline/historical/stage_jacottet_exercises.py\`

- Extracts 44 bilingual exercise pairs from the lesson sections.
- Formats them as corpus entries for the \`attestations\` system.

## 4. Morphological Integration
**Module:** \`pipeline/linguistics/architect.py\`

- **Nasal Mutations:** 12 rules added to \`JACOTTET_NASAL_RULES\`.
- **Logic:**
    - Prioritizes digraphs (e.g., \`hl\` -> \`ntlh\`) over single characters.
    - Handles initial vowel mutation by prepending \`nk\` (e.g., \`araba\` -> \`nkaraba\`).
    - Aligned with Class 9 adjective agreement tests.

## 5. Injection Pipeline
**Script:** \`pipeline/export/inject_historical_entries.py\`

- Added \`historical/staged/staged_jacottet_final.json\` and \`historical/staged/staged_jacottet_exercises.json\` to the default injection list.

---
*Last Updated: May 2026*
