# EGID0 CrewAI Agent Architecture

**Status:** Initial bootstrap on an isolated branch; not deployed and not connected to production data.

## 1. Objective

Introduce a controlled, server-side multi-agent capability for EGID0 without changing EGID1 or weakening the existing Supabase security model.

## 2. Architecture decision

Use a **Flow-first** design. CrewAI Flow owns request validation, state, execution status, and future approval checkpoints. A Crew is invoked for bounded specialist work. This follows CrewAI's current production guidance to use Flows as the application backbone and Crews for collaborative tasks.

## 3. Initial agents

| Agent | Responsibility | Initial permissions |
|---|---|---|
| Platform Architect | Scope, architecture, dependencies, implementation sequence | Read prompt only |
| Security Reviewer | Privacy, RLS, authorization, data integrity, test gates | Read prompt only |
| Industrial & Commercial Analyst | Fit with EGID0 sectors, workflows, and business model | Read prompt only |
| Flow Orchestrator | Validate request, run specialists, track status | Control flow only |
| Human Administrator | Review and approve recommendations | Human-only |

GIS, financial analytics, expert matching, sector intelligence, and document-processing agents are future modules. They must not be enabled until their data sources, legal basis, access policies, and validation tests are defined.

## 4. Initial integration contract

- Runtime: separate Python service under `agent-runtime/`.
- API: `GET /health`, authenticated `POST /v1/agent/plan`.
- Authentication: server-side Bearer token stored in the host's secret manager.
- Frontend: no direct browser-to-agent call with a secret. A trusted backend/proxy must mediate requests.
- Output status: `awaiting_admin_review`; advisory output is not an approved business decision.
- Data: send only the minimum sanitized request text required for the task.

## 5. EGID0 security constraints

1. EGID1 is out of scope and must not be edited.
2. Supabase RLS remains the authorization boundary; UI state is not authorization.
3. No service-role key, database password, or agent token in Git or browser variables.
4. No direct database writes or Storage access from the initial Crew.
5. No automatic expert approval, booking confirmation, financial action, or listing publication.
6. Private voice evidence remains private; do not send original audio to the agent service in this bootstrap.
7. Do not add general image/video/document upload paths.
8. All consequential changes require explicit human approval and audit logging.

## 6. Delivery phases

| Phase | Work | Exit condition |
|---|---|---|
| 0 — Bootstrap | Agent runtime, Flow, API contract, permission policy | Static review and local import/startup tests pass |
| 1 — Staging | Deploy isolated service; set secrets in host dashboard | Health check, auth tests, rate limits, logs reviewed |
| 2 — Read-only EGID0 integration | Server-side proxy and sanitized test payloads | No browser secrets; no unauthorized data access |
| 3 — Domain crews | Sector, GIS, expert matching, project analysis | Ground-truth datasets and evaluation suite exist |
| 4 — Controlled actions | Narrow tools with approval gates | Threat model, RLS tests, audit trail, rollback tested |

## 7. Required credentials and deployment choices

The repository does not contain CrewAI AMP or hosting credentials. Before live connection, the owner must authenticate to the selected deployment platform and add the model API key and `EGID_AGENT_API_TOKEN` through its secret manager. Never paste secrets into chat or commit them to GitHub.

## 8. Verification checklist

- [ ] Python 3.11+ environment installs dependencies.
- [ ] API starts and `GET /health` returns healthy.
- [ ] Missing/incorrect Bearer token is rejected.
- [ ] Valid token can request an advisory plan.
- [ ] Empty and oversized prompts are rejected.
- [ ] No credentials are present in Git history or build artifacts.
- [ ] No Crew tool has write access.
- [ ] Output remains `awaiting_admin_review`.
- [ ] EGID0 frontend communicates only through a trusted backend.
- [ ] EGID1 remains unchanged.
