PYTHON ?= $(shell [ -x .venv/bin/python3 ] && echo .venv/bin/python3 || echo python3)

.PHONY: source-records install install-ocr test validate-schema validate-all check-lexicon record-lexicon-ids normalize-lexicon prune-backups ci enrich-dry enrich-write review-stage wordlist split-datasets join-view inject-historical enrich-historical init-db warden-check agreement-check architect-check red-dog-test

install:
	$(PYTHON) -m pip install -r requirements.txt

install-ocr:
	$(PYTHON) -m pip install -r requirements-ocr.txt

test:
	PYTHONPATH=. $(PYTHON) -m unittest discover -s tests -t . -v

validate-schema:
	$(PYTHON) -m unittest tests.schemas.test_dictionary_schema -v

validate-all:
	PYTHONPATH=. $(PYTHON) -m unittest tests.schemas.test_dictionary_schema tests.schemas.test_data_integrity tests.schemas.test_lexicon_quality tests.schemas.test_split_schemas tests.schemas.test_source_records tests.schemas.test_equivalents tests.schemas.test_lexical_entries tests.export.test_split_datasets tests.export.test_split_native_pipeline -v
	@echo "Checking for lexicon normalization..."
	@grep -q "usage_example" data/lexicon.json && (echo "Error: lexicon.json contains usage_example fields. Run 'make normalize-lexicon'." && exit 1) || echo "Lexicon is normalized."

source-records:
	$(PYTHON) pipeline/export/build_source_records.py
	$(PYTHON) pipeline/export/build_equivalents.py
	$(PYTHON) pipeline/export/build_lexical_entries.py

check-lexicon:
	$(PYTHON) pipeline/export/lexicon_quality.py

# Run after adding entries; refuses while any check fails
record-lexicon-ids:
	$(PYTHON) pipeline/export/lexicon_quality.py --record

normalize-lexicon:
	$(PYTHON) pipeline/export/normalize_lexicon.py

prune-backups:
	$(PYTHON) pipeline/cleanup_backups.py

ci: validate-all test

enrich-dry:
	$(PYTHON) pipeline/enrichment/enricher.py --mode split --dry-run --source-label "JW Bible - Genesis 1"

enrich-write:
	$(PYTHON) pipeline/enrichment/enricher.py --mode split --source-label "JW Bible - Genesis 1"

review-stage:
	$(PYTHON) pipeline/enrichment/review_enrichment_diff.py --base data/legacy/dictionary.json --candidate data/legacy/dictionary.enriched.json --output reports/enrichment_diff.md

wordlist:
	$(PYTHON) pipeline/export/extract_wordlist.py --dictionary data/lexicon.json --output reports/wordlist.md

split-datasets:
	$(PYTHON) pipeline/export/split_datasets.py --dictionary data/legacy/dictionary.json --lexicon-out data/lexicon.json --corpus-out data/corpus.json --attestations-out data/attestations.json

join-view:
	$(PYTHON) pipeline/export/join_view.py --lexicon data/lexicon.json --corpus data/corpus.json --attestations data/attestations.json --output data/dictionary.joined.json

inject-historical:
	$(PYTHON) pipeline/export/inject_historical_entries.py --lexicon data/lexicon.json --corpus data/corpus.json --attestations data/attestations.json --staged-files "historical/staged/staged_casalis_a.json,historical/staged/staged_mabille_a.json"
	$(PYTHON) pipeline/export/build_source_records.py
	$(PYTHON) pipeline/export/build_equivalents.py
	$(PYTHON) pipeline/export/build_lexical_entries.py

enrich-historical:
	$(PYTHON) pipeline/enrichment/enrich_historical.py

init-db:
	$(PYTHON) pipeline/init/pems_init_db.py --output data/pems_core.db
	$(PYTHON) pipeline/init/seed_orthography.py
	$(PYTHON) pipeline/init/seed_exceptions.py
	$(PYTHON) pipeline/init/seed_adjectives.py
	$(PYTHON) pipeline/init/seed_morphology.py
	$(PYTHON) pipeline/init/seed_noun_lexicon.py

warden-check:
	@echo "Verifying Warden: 'tjhuna ya me oena'..."
	@PYTHONPATH=. $(PYTHON) pipeline/linguistics/normalize_orthography.py --text "tjhuna ya me oena" | grep "chuna ea me oena"

agreement-check:
	@echo "Verifying Agreement Engine..."
	@PYTHONPATH=. $(PYTHON) -m unittest tests.linguistics.test_agreement -v | grep -E "(possessive|adjective|agreement)" | head -5

architect-check:
	@echo "Verifying Morphological Architect..."
	@PYTHONPATH=. $(PYTHON) -m unittest tests.linguistics.test_architect tests.linguistics.test_mutation_zones -v | tail -15

red-dog-test:
	@echo "🐕 Running Red Dog Test: Ntja o fubelu -> Ntja e nkhubelu"
	@PYTHONPATH=. $(PYTHON) -m unittest tests.linguistics.test_mutation_zones.TestMutationZones.test_red_dog_mutation_fubelu_to_khubelu -v

# Enhanced OCR Stack targets
test-enhanced-ocr:
	@echo "Testing Enhanced OCR Stack..."
	PYTHONPATH=. $(PYTHON) pipeline/ocr/test_casalis_extraction.py

ocr-casalis-batch:
	@echo "Running enhanced OCR on Casalis OCR splits..."
	PYTHONPATH=. $(PYTHON) pipeline/ocr/enhanced_ocr_stack.py ocr_splits/casalis_a/ -o historical/casalis/enhanced_ocr_results.json --engine tesseract --languages eng

ocr-enhance-sesotho:
	@echo "Applying Sesotho enhancements to OCR results..."
	PYTHONPATH=. $(PYTHON) pipeline/ocr/sesotho_ocr_enhancer.py historical/casalis/enhanced_ocr_results.json -o historical/casalis/sesotho_enhanced_results.json

install-surya:
	@echo "Installing Surya OCR (requires network connectivity)..."
	$(PYTHON) -m pip install surya-ocr

list-ocr-engines:
	@echo "Available OCR engines and capabilities:"
	PYTHONPATH=. $(PYTHON) pipeline/ocr/enhanced_ocr_stack.py . --list-engines

ocr-full-pipeline: ocr-casalis-batch ocr-enhance-sesotho
	@echo "Full enhanced OCR pipeline completed"
