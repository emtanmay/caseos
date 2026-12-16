# CaseOS v0.7 — Legal research workspace

A focused, single-action Indian legal research prototype. Describe an issue, optionally change the detected topic, and select **Understand my case**. Topic detection is a browser-local keyword heuristic, not AI legal reasoning. The original description is not sent to the backend; only preset public legal queries (or user-entered general terms for Other) are transmitted. Do not enter confidential data. Reports are topic-level research, not personalized legal opinions.

## Deploy to your existing Vercel project

1. Extract the ZIP. Upload the files inside the ZIP to the root of the existing GitHub repository (not a nested folder). Replace app.py, index.html and providers.py; add focused.py and topics.json. Keep the remaining configuration and tests.
2. Commit to the production branch. Check the newest deployment has that commit. Open the production domain, not an older deployment URL.
3. Verify `/openapi.json` reports version `0.7`. `/api/config` shows the configured model, not whether its key is valid.
4. No new credentials are required. Existing GEMINI_API_KEY and GEMINI_MODEL variables are optional. AI summaries are drafts, disabled automatically when no evidence exists. The site remains usable when AI fails. Use a supported model in your account. Do not publish API keys.

## Local run

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app:app --reload
```

Open http://127.0.0.1:8000. Run `python -m unittest discover -v` for local tests.

## Data and limitations

- Two related queries for each preset legal topic, searched across Courts & Cases and Kanoon.dev. Courts & Cases caps search at ten results per call; Kanoon requests twenty. Up to fifty distinct case listings are displayed, depending on provider response and overlap. Up to four cases per provider are inspected for available evidence; listings without retrieved excerpts are labelled accordingly.
- No new corpus was downloaded or indexed. Coverage is still limited by the two providers and their rate limits. A separate archive index using the CC BY 4.0 AWS Supreme Court and High Court datasets is a future expansion. Provider docs: https://courtsandcases.com/developers.html and https://api.kanoon.dev/.
- Search and provider errors are handled without generating fictitious cases. Outcome excerpts are not full judicial reasoning. Full-text passages are machine extracted and ranked lexically. Cross-provider deduplication uses title, court and date where all are supplied; it is imperfect.
- AI citation IDs are checked but the cited text may not substantiate a claim. The system does not verify whether law is current, precedents binding, or a case factually comparable. Do not rely on the product for deadlines or legal advice. Advocate review and production privacy/security, access controls, rate limiting and service terms review remain necessary.
- Existing v0.4 endpoints are retained for compatibility. The redesigned frontend uses POST /api/understand. Local tests use synthetic mocked fixtures, not real-case claims. Live external requests could not be tested due to DNS restrictions in the development environment.
- Vercel Hobby is for personal noncommercial use; check applicable plan and provider terms before launching commercially.

## v0.6 workspace
Adds sidebar navigation, tab-local matters and saved research, editable request-letter template and local line-based document comparison. No persistent storage, AI drafting, conversational follow-ups or new judgment corpus. Existing provider and Gemini configuration unchanged. Browser interaction and live APIs not verified.


## v0.7 follow-up research
Follow-up questions reuse the selected legal topic, query both providers again, and retain report history in the browser tab. Preset questions cover evidence, court reasoning, objections and remedies. Custom general questions require confirmation before sending to external providers. No confidential narrative is sent. Existing limitations and AI/provider configuration remain unchanged.
