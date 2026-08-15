Docs/wiki/sources/ — Raw source guidance

Place raw sources here (PDFs, text dumps, scraped HTML, images). Naming guidelines:
- casalis-<pages>-YYYY.pdf
- mabille-<pages>-YYYY.pdf
- lexicon-export-YYYY.json

Do not duplicate lexicon.json; reference it from pages where needed.

Ingestion workflow (manual):
1. Add or commit the source to docs/wiki/sources/
2. Run the ingestion step (LLM reads one source at a time and writes/updates pages)
3. Record the ingestion in log.md with date and notes

