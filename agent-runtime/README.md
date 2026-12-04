# EGID0 CrewAI Agent Runtime

A separate server-side agent service for EGID0. This bootstrap is intentionally **read-only and advisory**: it can produce plans and reviews, but it cannot write to Supabase, change platform records, approve experts, confirm bookings, publish listings, or deploy code.

## Architecture

- CrewAI **Flow** controls each request and its lifecycle.
- A small Crew contains three specialist agents: platform architect, security reviewer, and industrial/commercial domain analyst.
- FastAPI exposes a server-side endpoint for EGID0 backend integration.
- Every generated result is marked `awaiting_admin_review`.
- No browser-side API key, database service-role key, or external system credentials are included.

## Local setup

Requirements: Python 3.11+ and an OpenAI API key (or a compatible model-provider configuration supported by CrewAI).

```bash
cd agent-runtime
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
# Fill secrets locally; never commit .env
uvicorn egid_agents.api:app --host 127.0.0.1 --port 8080
```

Health check: `GET /health`

Authenticated planning endpoint: `POST /v1/agent/plan`

```json
{ "request": "Review the proposed industrial property intake workflow." }
```

Send `Authorization: Bearer <EGID_AGENT_API_TOKEN>`. The endpoint returns an advisory result only.

## EGID0 integration boundary

The React/Vite browser must **not** call this service with a secret token. Integrate through a trusted server-side API/proxy only. Keep the CrewAI endpoint private or protected by TLS, authentication, rate limits, request-size limits, and server-side logging controls.

## Environment variables

See `.env.example`. Store real values in the hosting provider's secret manager. Do not put secrets in GitHub, frontend `VITE_*` variables, issue comments, or chat messages.

## Deployment

This folder is ready for a separate Python service deployment. Before deploying, choose the hosting target and add secrets through its dashboard. CrewAI AMP is an alternative deployment path; it requires a CrewAI account/CLI authentication and a configured project. No AMP or hosting credentials are embedded here.

## Safety gates before production

1. Review the data classification and allowed prompt fields.
2. Add PII minimization/redaction before sending any user input to an LLM.
3. Test authentication, rate limiting, timeout, and error handling.
4. Confirm no secrets appear in logs or model traces.
5. Add explicit human approval before any future write-capable tool is enabled.
6. Run security review and staging tests before connecting real EGID0 workflows.
