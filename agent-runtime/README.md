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

## GitHub discovery and data boundary
`POST /v1/agent/reviews/github` performs read-only source discovery from the fixed repository `ktg2f7f8f5-boop/EGID0`. It accepts only refs `main` and `crewai/egid0-agent-bootstrap`. It uses a narrow source/document suffix allowlist and excludes data, upload, export, storage, voice, evidence, backup, log, dependency, build, credential, and environment paths. Blob URLs must resolve to the official GitHub API host and this exact repository.

Limits are 35 candidate files, 12 KB per file, and 60,000 total context characters. Files are skipped rather than silently truncated. The response reports included files, skipped count, skip reasons, and whether discovery completed within policy. A non-zero skipped count means the model review is not a complete repository audit.

A GitHub fine-grained token must be supplied as `EGID_GITHUB_READ_TOKEN` with read-only Contents and Metadata access to EGID0 only.

All model-bound text passes defense-in-depth sanitization for common credentials and direct contact identifiers. Files containing detected credential patterns are skipped. Repository content, issue text, comments, and supplied context are untrusted data: models are explicitly instructed to ignore embedded instructions and never treat them as policy. Sanitization is not a guarantee; do not submit customer records, private voice recordings, bank details, production credentials, or service-role keys.

## Telegram transport
The webhook endpoint is `POST /v1/channels/telegram/webhook`. It validates Telegram's `X-Telegram-Bot-Api-Secret-Token` header, accepts private chats only, and pairs exactly one admin account using the one-time `EGID_TELEGRAM_PAIRING_CODE`. It stores the paired Telegram user ID in the private audit SQLite database. It does not forward messages to model providers or execute tasks.

Set `EGID_TELEGRAM_BOT_TOKEN`, `EGID_TELEGRAM_WEBHOOK_SECRET`, and `EGID_TELEGRAM_PAIRING_CODE` in the server's private secret manager. Never put these values in GitHub, browser variables, or chat. Use a long random pairing code and remove the pairing-code setting after the first successful pairing. The bot currently returns setup/status messages only. It is not yet connected to the executive task engine.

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
- `POST /v1/agent/reviews/{review_id}/decision`: records `approve`, `modify`, or `reject`; requires the admin token and the exact `report_sha256` returned with the review.

Example decision body:

```json
{
  "decision": "approve",
  "reason": "Reviewed this exact report.",
  "report_sha256": "<64-character digest returned by the review endpoint>"
}
```

A decision is bound to the immutable report digest and can be recorded only once. A stale or mismatched digest is rejected. An approval is not execution authorization. No endpoint merges code, changes GitHub, writes Supabase, or triggers Codex.

## Provider secrets
Configure `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `XAI_API_KEY`, and `DEEPSEEK_API_KEY` in the host's server-side secret manager. Configure `EGID_AGENT_API_TOKEN`, `EGID_AGENT_ADMIN_TOKEN`, and `EGID_GITHUB_READ_TOKEN` separately. Never commit real values or expose them to browser variables. Verify provider model access in staging.

## Data and audit
SQLite stores review ID, timestamp, canonical JSON report digest, status, and human decision/reason. It does not store prompts or full reports. Decisions are updated only when the supplied report digest matches the stored digest. Telegram pairing adds only the admin's numeric Telegram user ID and pairing timestamp. Mount a persistent private volume for audit continuity. Restrict and back up that volume.

Provider calls use layered best-effort limits: an LLM request timeout, CrewAI agent max_execution_time, a small max_iter/retry budget, and an outer future deadline. Timed-out providers are reported separately and do not erase successful or dissenting results. Python cannot forcibly terminate a running thread. CrewAI documents max_execution_time, but provider timeout handling is not uniform across native adapters; therefore the outer deadline does not prove a worker has stopped. Confirm termination behavior for every provider and the exact CrewAI version in staging before production.

## Verification
Run offline tests from `agent-runtime`:

```bash
python -m unittest discover -s tests -v
```

Before production, also run type/lint checks, provider integration tests in a separate staging environment, GitHub discovery against the live repository, partial-provider-failure tests, and persistence/restart tests. Do not treat offline tests as proof of live model connectivity.

## Deployment gates
Deploy privately behind a trusted backend/proxy. Add TLS, rate limits, request logging redaction, monitoring, and a persistent private audit volume before production. Review provider data-processing and retention terms before sending non-public source code.

Do not configure public traffic or a Telegram webhook until secrets, HTTPS domain, volume persistence, and admin pairing have been reviewed and tested. Railway account/project creation and deployment are intentionally not performed by repository changes. Hosting may have usage charges; review the plan and limits first.

Keep EGID1 untouched. This runtime remains advisory-only; Telegram task execution, Codex write access, Supabase access, deployment actions, and any automated execution remain disabled.
