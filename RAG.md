# CaseOS judgment library

The first release includes selected Supreme Court texts from the Indian Supreme Court Judgments dataset via Kanoon.dev. Each record includes its source PDF, CC BY 4.0 attribution, date, and extracted pages. Normalisation and chunking are modifications. This historical sample is incomplete and subsequent treatment is unchecked.

POST /api/library/search accepts JSON with a text field. By default this endpoint searches the PDF collection only. The website includes include_archive=true to search the public archive as well. Server and host logs should still be treated as potentially sensitive. GET /api/library reports the index version. POST /api/guide combines library passages with provider results and sends them with the account to Gemini after consent. Use synthetic or non-sensitive scenarios only. Quotes are checked for containment, not legal correctness.

At cold start the library builds BM25 postings and sparse vectors from curated concept groups. Search combines these with domain filters. This is not a neural embedding model. Rerun relevance checks after adding records. Headnotes, OCR errors and party submissions may occur in excerpts.

## Add reviewed judgments

Run python ingest.py feed.json in a separate development checkout. The input is a JSON array of objects with meta and pages as returned by the CaseOS case endpoint for full-text Kanoon.dev judgments. Include only approved public material with no restricted identities. Check page numbers and potential redactions manually before publishing. The importer accepts selected AWS source hosts with CC BY 4.0 metadata. It replaces matching IDs and writes library.json.gz atomically. Keep raw feeds outside Git. Add domain filters in rag.py and run python -m unittest discover before committing the compressed library. Restart the server after updating.

This deployment rebuilds its small read-only index per worker. 

## Wider archive

The guide and the no-AI search also use a directory covering 14,650,082 input rows from the [Indian Court Decisions dataset by overthelex](https://huggingface.co/datasets/overthelex/indian-court-decisions), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See batch/process.py for the pinned revision. The 36 English topic filters matched at least once on 5,735,000 rows. Records may repeat or contain transcription errors. We normalise whitespace, select excerpts and calculate overlap. These are research leads. They carry no assurance of precedential value, identity, current validity or completeness.

We choose up to two High Court blocks and one Supreme Court block by topic density. An archive request sends only public file byte ranges to the dataset host, which could infer the topic. No story or name goes in the URL. Each block must pass range, size and SHA-256 checks. We cache public compressed blocks in worker memory only. The decoder supports just the pinned full_text format. Failure leaves local results intact. The reader checks at most 3,072 records for each request, ranks windows by word and concept overlap, and returns at most four candidates. English is strongest. Basic sensitivity filters cannot reliably remove all identifying data. Verify any passage against an original before use. Archive links identify dataset files, with split, zero-based row and normalised character offset provided separately.

To rebuild the directory, use both GitHub workflows at the same revision. Unpack the six topic artifact directories into indexes and the nine page artifacts into blocks. Run from the project root.

```sh
python batch/build_routes.py indexes blocks routes.json.gz
python -m unittest discover
```

GET /api/library shows directory totals. GET /api/library/sample exercises a fixed dealership example and returns coverage and row identifiers. Cold requests depend on network availability, bandwidth and host quotas. The service adds no paid search or embedding API.
