# LLM Wiki Ingestion Log

Tracks sources processed by the LLM and manual edits to the wiki.

| Date | Source | Pages/Range | Action | Notes |
|---|---|---:|---|---|
| 2026-05-04 | (initialised) | - | created wiki structure | scope: Sesotho lexicography |
| 2026-05-04 | /sources/pdfs/englishsothovoca00casauoft.pdf | 1-5 | ingested (front-matter) | two-column scanned; OCR artifacts; next: run pipeline on pages 10-30 |
| 2026-05-04 | /sources/pdfs/englishsothovoca00casauoft.pdf | 10-30 | pipeline extraction + LLM demo | produced raw JSON and test_casalis_cleaned.json; created initial wiki pages (5) |
| 2026-05-04 | /sources/pdfs/englishsothovoca00casauoft.pdf | 31-80 | pipeline extraction | produced raw JSON; created 20 heuristic wiki pages for review |

Add one line per ingestion or automated change. Include source path and short notes.


| 2026-05-04 | /sources/pdfs/englishsothovoca00casauoft.pdf | 10-200 | layout-aware tesseract OCR | produced 5378 extracted entries and 5378 markdown pages |
