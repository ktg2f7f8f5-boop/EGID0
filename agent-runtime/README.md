# EGID0 CrewAI Multi-Model Review Runtime

Server-side advisory service for EGID0. Four independent providers review the same bounded request: Gemini, Claude, Grok, and DeepSeek. CrewAI coordinates; it does not vote away disagreement or authorize execution.

## Responsibilities
- Gemini: repository and architecture analysis.
- Claude: code quality and architecture review.
- Grok: independent critical review and contradiction finding.
- DeepSeek: technical analysis and remediation proposals.
- CrewAI Flow: request validation and orchestration.
- Owner: approves, requests modification, or rejects each proposal.
- Codex: downstream implementation only after an individually approved scope.
- ChatGPT: independent review of model reports and Codex diffs.

The four reviews run independently and concurrently. Missing or failed providers remain visible; there is no silent model substitution, majority vote, or automatic consensus. No agent has GitHub, Supabase, Storage, financial, publishing, or deployment write tools.

## Setup
Python 3.11+ is required.

```bash
cd agent-runtime
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
uvicorn egid_agents.api:app --host 127.0.0.1 --port 8080
```

## API
- `GET /health`: provider readiness booleans only.
- `POST /v1/agent/reviews`: authenticated review; accepts a request and optional sanitized repository context. Requires `EGID_AGENT_API_TOKEN`.
- `GET /v1/agent/reviews/{review_id}/audit`: audit metadata; requires separate `EGID_AGENT_ADMIN_TOKEN`.
- `POST /v1/agent/reviews/{review_id}/decision`: records `approve`, `modify`, or `reject` with a reason; requires the admin token.

A recorded approval is not execution authorization. No endpoint merges code, changes GitHub, writes Supabase, or triggers Codex.

## Provider secrets
Configure `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `XAI_API_KEY`, and `DEEPSEEK_API_KEY` in the hosting provider's server-side secret manager. Optional model overrides are in `.env.example`. Verify each model ID and account access in staging. Never paste secrets into chat or commit them.

## Data and audit
Send only sanitized source excerpts and technical context. Never send customer personal data, bank details, private voice recordings, production credentials, or service-role keys. Review provider retention and source-code handling terms before sharing non-public code.

SQLite stores review ID, timestamp, a SHA-256 digest, status, and the human decision/reason. It does not store prompts or full reports. Mount a persistent private volume for the database; otherwise records may be lost on redeploy. Restrict and back up that volume.

Deploy as a private server-side service. A trusted backend/proxy must mediate requests; browser clients must never receive either bearer token or model keys. Add TLS, rate limits, redaction, and monitoring before staging.

## Remaining gates
1. Configure all four provider keys in isolated staging.
2. Test all four models and partial-failure handling.
3. Test separate API/admin authentication and one-time decision recording.
4. Test persistent-volume backup/restore.
5. Review provider terms, retention, and regional processing.
6. Add a least-privilege read-only GitHub connector in a separate reviewed change.
7. Keep Codex execution separate; review its diff and tests before owner approval.
8. Keep EGID1 untouched.
