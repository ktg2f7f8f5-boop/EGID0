# EGID0 CrewAI Multi-Model Review Runtime

Private server-side advisory service for EGID0. Gemini, Claude, Grok, and DeepSeek independently review the same bounded request. CrewAI coordinates; it does not vote away disagreement or authorize execution.

## Roles
- Gemini: repository and architecture analysis.
- Claude: code quality and architecture review.
- Grok: independent critical review and contradiction finding.
- DeepSeek: technical analysis and remediation proposals.
- CrewAI Flow: request validation and orchestration.
- Owner: approves, requests modification, or rejects each proposal.
- Codex: downstream implementation only after individually approved scope.
- ChatGPT: independent review of model reports and Codex diffs.

There is no majority vote or automatic consensus. No agent has write-capable GitHub, Supabase, Storage, financial, publishing, or deployment tools.

## GitHub discovery
`POST /v1/agent/reviews/github` performs read-only source discovery from the fixed repository `ktg2f7f8f5-boop/EGID0`. It accepts only refs `main` and `crewai/egid0-agent-bootstrap`. It excludes environment files, credentials, keys, build output, dependencies, and oversized files; it also skips content matching conservative secret patterns. Limits are 35 files, 12 KB per file, and 30,000 total context characters. The response lists included and skipped files. A GitHub fine-grained token must be supplied as `EGID_GITHUB_READ_TOKEN` with read-only Contents and Metadata access to EGID0 only.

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
- `POST /v1/agent/reviews`: review a supplied sanitized context; requires `EGID_AGENT_API_TOKEN`.
- `POST /v1/agent/reviews/github`: read-only EGID0 discovery and four-provider review; requires `EGID_AGENT_API_TOKEN`.
- `GET /v1/agent/reviews/{review_id}/audit`: audit metadata; requires separate `EGID_AGENT_ADMIN_TOKEN`.
- `POST /v1/agent/reviews/{review_id}/decision`: records `approve`, `modify`, or `reject`; requires the admin token.

A recorded approval is not execution authorization. No endpoint merges code, changes GitHub, writes Supabase, or triggers Codex.

## Provider secrets
Configure `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `XAI_API_KEY`, and `DEEPSEEK_API_KEY` in the host's server-side secret manager. Configure `EGID_AGENT_API_TOKEN`, `EGID_AGENT_ADMIN_TOKEN`, and `EGID_GITHUB_READ_TOKEN` separately. The agent and admin tokens must be different; the API fails closed if they match. Never commit real values or expose them to browser variables. Verify provider model access in staging.

## Data and audit
Only source code needed for the review is sent to model providers. Never send customer personal data, bank details, private voice recordings, production credentials, or service-role keys. Secret-pattern filtering is defense-in-depth, not a guarantee; review provider retention and source-code handling terms before sending non-public code.

SQLite stores review ID, timestamp, report digest, status, and human decision/reason. It does not store prompts or full reports. Mount a persistent private volume for audit continuity. Restrict and back up that volume.

The API applies SlowAPI request limits (120/minute default, with stricter per-route limits). Its default in-memory limiter is process-local: it is not a distributed quota and may reset on restart. Before multi-worker or multi-instance production, configure a shared Redis-backed SlowAPI storage URI and a trusted-proxy/IP strategy; do not treat the in-memory limiter as production-grade distributed abuse protection. Deploy privately behind a trusted backend/proxy. Add TLS, request logging redaction, monitoring, and a persistent private audit volume before production.

## Remaining gates
1. Supply server-side credentials for all four model providers and test live calls.
2. Supply a fine-grained, read-only GitHub token scoped only to EGID0.
3. Test GitHub source discovery against the live repository and inspect included paths.
4. Test partial provider failure and dissent preservation.
5. Test separate API/admin authentication and audit persistence.
6. Review provider data-processing and retention terms.
7. Keep Codex execution separate; inspect its diff and tests before owner approval.
8. Keep EGID1 untouched.
