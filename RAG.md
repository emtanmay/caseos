# CaseOS judgment library

The first release includes selected Supreme Court texts from the Indian Supreme Court Judgments dataset via Kanoon.dev. Each record includes its source PDF, CC BY 4.0 attribution, date, and extracted pages. Normalisation and chunking are modifications. This historical sample is incomplete and subsequent treatment is unchecked.

POST /api/library/search accepts JSON with a text field. It sends no requests to third parties. Server and host logs should still be treated as potentially sensitive. GET /api/library reports the index version. POST /api/guide combines library passages with provider results and sends them with the account to Gemini after consent. Use synthetic or non-sensitive scenarios only. Quotes are checked for containment, not legal correctness.

At cold start the library builds BM25 postings and sparse vectors from curated concept groups. Search combines these with domain filters. This is not a neural embedding model. Rerun relevance checks after adding records. Headnotes, OCR errors and party submissions may occur in excerpts.

## Add reviewed judgments

Run python ingest.py feed.json in a separate development checkout. The input is a JSON array of objects with meta and pages as returned by the CaseOS case endpoint for full-text Kanoon.dev judgments. Include only approved public material with no restricted identities. Check page numbers and potential redactions manually before publishing. The importer accepts selected AWS source hosts with CC BY 4.0 metadata. It replaces matching IDs and writes library.json.gz atomically. Keep raw feeds outside Git. Add domain filters in rag.py and run python -m unittest discover before committing the compressed library. Restart the server after updating.

This deployment rebuilds its small read-only index per worker. Move to persistent indexed storage and batch ingestion before scaling to large court collections.
