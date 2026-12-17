# CaseOS cloud batch index

The workflow in .github/workflows/caseos-batch.yml uses standard Ubuntu runners. It reads three Supreme Court and three High Court Parquet files from [Indian Court Decisions](https://huggingface.co/datasets/overthelex/indian-court-decisions), published by overthelex under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The revision is fixed in process.py. A dataset row is an input record. Repeated judgments, orders and extraction errors can exist.

## What it produces

Each output directory has a manifest with source, record counts, topic frequencies and a checksum. In topics.u64.gz the eight bytes at offset 8 times the zero-based row number encode which English phrases matched. Each bit maps to a label in manifest order. A zero value means no configured phrase matched. An individual item can have several flags. The processing does not deduplicate rows or validate legal interpretations. The index does not contain text, semantic embeddings or case outcomes. It is a first-pass filter, separate from the live CaseOS RAG library.

## Verify and retrieve

Unzip the six job artifacts into one directory named indexes. GitHub retains these artifacts for seven days. Use Python 3.12 in a clean environment, from the repo root.

```sh
python -m pip install -r batch/requirements.txt
python batch/check_batch.py
python batch/verify.py indexes
python batch/verify.py indexes --topics dealer consumer
```

Use --allow-partial only to inspect an unfinished collection. The verifier rejects wrong revisions, overlapping duplicate partitions, broken hashes and incorrect row counts. It lists up to 10 candidate positions for the intersection of all requested topics. Each position specifies a court group, split and zero-based row number.

```sh
python batch/lookup.py indexes/supreme_court-test-0-5019 4850
```

The lookup retrieves the relevant Parquet row group and prints only labels and text length. Pass --local-parquet with the matching dataset file to avoid a network download. For private manual verification, add --private-output with a new filename outside the repo. Check for sensitive records and verify passages against the court original before relying on them or using them in public answers.

## Restarting jobs

Rerun failed jobs from the Actions run to retain completed partitions. The workflow also accepts manual runs. For debugging a bounded slice in a separate folder, use the command below. The stop position is exclusive. Partial slices do not qualify as complete partitions.

```sh
python batch/process.py high_courts test --start 0 --stop 1000 --out sample
```

Rebuild all partitions together after changing the topic vocabulary or revision. Do not include private user stories, keys or case documents in batch job inputs.
