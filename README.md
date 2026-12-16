## v0.8 Personalised intake
Personalised mode sends the narrative and replies to Gemini through CaseOS with consent. Only reviewed keywords go to judgment providers. Local-only narrative statements below apply to topic search. Quote matching does not establish legal validity.

# CaseOS v0.7 — Citizen-first legal guide

Start with your situation, not a legal classification. The professional workspace with follow-ups remains available at `/workspace`.

Production entry points: `/` for the citizen guide, `/workspace` for professional research. Check `/api/config` for edition Universal. Vehicle service complaints use dedicated warranty and dealer searches.

## Deploy

Replace the files in the existing GitHub repository with the contents of this archive (root level, including `universal.py`, `focused.py`, `topics.json`, `workspace.html`). Vercel FastAPI configuration is included. In Vercel Settings → Environment Variables set `GEMINI_API_KEY` and a working `GEMINI_MODEL` for Production. Redeploy, open the production domain, and confirm `/openapi.json` has version `0.7`. `/api/config` reports model and key presence, not key validity. `/api/provider-check` probes judgment providers. Do not commit an actual key.

Local: `pip install -r requirements.txt`, then `uvicorn app:app --reload`. Tests: `python -m unittest discover -v`.

## What's included
- Three optional role choices: defence, claim, prevention. English/Hindi/Hinglish keyword-based topic detection; eight optional everyday issue tiles and specific topic chips for correction. Short/uncertain descriptions trigger optional three-question chips. Long recognized stories can go directly to research. Classification is heuristic, not comprehensive.
- Typed text is browser-only; public topic queries go to the judgment providers. Speech recognition uses the browser's implementation and may transmit audio to its speech service. Photo transcription uses Gemini with explicit consent; JPEG/PNG/WebP up to 2 MB. Review transcription and redact confidential material before upload.
- Five report blocks: stakes, next steps, similar judgments, evidence checklist, official support routes. Five risk layouts, including hybrid. Entered amount is explicitly a user-provided amount, not an estimated award. Unverified jail terms, fines, bail, custody, maintenance and compensation stay unknown. Forum suggestions are conditional.
- Multi-provider retrieval using the existing Courts & Cases and Kanoon.dev adapters: up to 50 listings and bounded evidence retrieval. Added topics for cyber fraud, cheque dishonour, roads, civic issues, builders and insurance. No new independent corpus imported. Actual availability is provider-dependent. AI findings are draft summaries, not verified legal conclusions. Relief/adverse panels require citation IDs referencing full-text passages; even those require human verification. Outcome-only excerpts do not establish reasons.
- English UI, Simple/Court modes, optional regional-language speech and AI translation of report blocks. Device/browser voice support varies. Translation requires consent, Gemini availability, and may contain errors; original source controls. This is not a fully localized UI. Court mode exposes original evidence context, section/article mentions where present, and source coverage; it does not certify the applicable law or forum.
- Official legal aid, Lok Adalat/mediation, traffic Virtual Courts, cybercrime, and e-filing links. Eligibility is not determined. Legal aid: https://nalsa.gov.in/legal-aid/ ; NALSA FAQ: https://nalsa.gov.in/faqs/ ; Virtual Courts: https://vcourts.gov.in/ ; cybercrime: https://cybercrime.gov.in/ ; e-filing: https://filing.ecourts.gov.in/ ; India Code: https://www.indiacode.nic.in/ .

## Tests and production limitations
39 backend unit/integration tests, JavaScript syntax validation, and Chromium DOM interaction checks using mocked API data (not live provider calls). Browser network access was blocked in the test environment, so browser checks injected local fixtures. Live API keys, microphone recognition, regional speech voices, and real photo transcription remain unverified. No real legal data is included in test fixtures.

Before public launch: add authentication, per-user rate limits and abuse controls to protect API quota; obtain privacy/legal review and suitable data-processing terms before allowing confidential documents; add verified statute versions and jurisdiction/limitation rules, advocate-reviewed risk assessment, multilingual usability tests, secure storage if needed, and an independent judgment corpus. Never treat this app as a substitute for legal counsel. No legal outcome or eligibility is guaranteed.
