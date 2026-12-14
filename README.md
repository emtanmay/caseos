# CaseOS v0.1
Local legal research prototype. Python 3.10+.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```
Open http://localhost:8000. Windows activation: `.venv\Scripts\activate`.
Docker alternative: `docker build -t caseos .` then `docker run --rm -p 127.0.0.1:8000:8000 caseos`.

Enter private notes separately from public keywords. Explicitly approve the public query before it is sent to Kanoon.dev. The service logs search requests; never send confidential facts. Notes are held in the browser tab and can be exported locally as JSON. The app uses no paid LLM, no fake cases, and no API key. Internet connectivity required. Provider docs: https://api.kanoon.dev/ ; coverage: https://api.kanoon.dev/v1/coverage. Source attribution appears in the case viewer; underlying dataset CC BY 4.0. Verify provider terms before commercial use.

The extractor uses keyword and phrase heuristics to find possible reasoning, disposition and evidence passages. It is NOT a legal outcome model, does not establish holdings, and does not verify subsequent treatment or current law. Original PDFs must be reviewed. No automated personalized legal advice or win probability. No authentication or production security; run locally only. No live provider test possible in build environment (DNS unavailable). Tests use mocked responses only. No full browser or Docker build test performed.

Next: advocate-reviewed evaluation, hybrid retrieval, source-validated LLM synthesis, statute versioning, citation graph, access controls and privacy review.
