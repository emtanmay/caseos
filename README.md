# CaseOS v0.2 — evidence-first legal research

Public-data research prototype, not legal advice. No fictional judgments in application data. Do not use with confidential user information or launch commercially yet.

## Deploy to Vercel
1. Extract this ZIP. Upload **the contents of the extracted folder** to your GitHub repository root, including app.py, index.html, requirements.txt, and vercel.json. Commit on the default branch. Do not upload only the ZIP or any secrets.
2. Import your repository at https://vercel.com/new. Framework FastAPI, root directory ./, defaults for build/install/output. Redeploy if updating an existing project.
3. Open the assigned URL. Visit /api/health (local service only), /api/provider-check (live provider probe), and /api/config. Use the Check provider connection button in the app.
4. Search public keywords, e.g. anticipatory bail, then Build evidence brief. Kanoon.dev indexes Supreme Court and limited Gujarat High Court judgments; no API key needed.
5. Optional AI: create a Gemini key at https://aistudio.google.com/apikey. In Vercel Settings > Environment Variables add GEMINI_API_KEY and GEMINI_MODEL (a currently available generateContent model ID; code defaults to gemini-2.5-flash). Redeploy. Enable the optional AI checkbox. Free quota and model availability vary. For public deployment restrict access and configure rate limits before enabling paid or quota-bearing AI.

## Local setup
Python 3.10+.
```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```
Open http://localhost:8000 (not index.html directly). To enable AI locally, export GEMINI_API_KEY and GEMINI_MODEL in the shell before starting; .env.example is illustrative, not auto-loaded. Docker alternative: docker build -t caseos . ; docker run --rm -p 127.0.0.1:8000:8000 caseos.

## Features and architecture
Search provider -> retrieve up to four documents concurrently -> rank page chunks using BM25-style lexical retrieval -> optional Gemini synthesis -> validate evidence IDs -> show original page extracts and PDF links. This is basic retrieval-augmented generation, not semantic/vector retrieval. Citation ID validation does NOT establish that the cited passage entails the claim. Read original documents, verify subsequent treatment, jurisdiction and applicable law with an advocate. Extracted text may be erroneous; passages can include party submissions. Statute endpoint /api/statute/{act}/{section} supports only the provider's indexed acts. No automatic legal validity checks. No win scores. Private notes remain in browser memory; export locally. Search terms and optionally public excerpts leave the browser; provider logs queries. Never enter confidential facts in search terms. No automatic user-fact processing. No persistent cloud storage or authentication wired up.

## Optional database preparation
supabase_schema.sql creates an owner-only workspace table with RLS for future authenticated integration. It is not required for deployment and has not been run against Supabase. Do not add a service-role key to browser code. Authentication, persistence, semantic embeddings, all-court ingestion, lawyer evaluation and commercial controls remain future work.

## Testing
`python -m unittest discover -v` runs local tests using synthetic mock provider responses; fixtures are not displayed to users. JavaScript syntax checked. Live provider access failed in build environment (DNS). Gemini, Vercel deployment, database and browser interactions have not been live-tested. See provider docs https://api.kanoon.dev/ and Vercel docs https://vercel.com/docs/frameworks/backend/fastapi. Underlying judgment data CC BY 4.0; keep source attribution and check provider terms, privacy law and professional-practice restrictions before commercial use.

## v0.3 — provider failover
Courts & Cases is tried first, then Kanoon.dev. No new API key is required. The alternative provider offers case metadata and attributed outcome excerpts, not full judgment text. Open the case page to inspect the actual reasoning. Live response schemas and connectivity have not been verified; adapter tests use synthetic fixtures. Both services may be unavailable. Check `/api/provider-check` for independent diagnostics. Keep existing Vercel environment variables. Upload all files including `providers.py`, commit, and redeploy. Verify provider terms before commercial use.
