# EGID0 CrewAI Multi-Model Review Architecture

**Status:** Four-provider review, owner decision audit, and bounded read-only GitHub discovery implemented on an isolated branch. Not deployed and not connected to live provider credentials.

## Governance
The platform owner is the sole final decision-maker. CrewAI coordinates; Gemini, Claude, Grok, and DeepSeek provide independent opinions; ChatGPT reviews their reports and Codex diffs; Codex implements only individually approved changes. No model can approve its own proposal or execute consequential actions.

## Provider assignments
| Provider | Assignment | Secret |
|---|---|---|
| Gemini | Repository and architecture analysis | GEMINI_API_KEY |
| Claude | Code quality and architecture review | ANTHROPIC_API_KEY |
| Grok | Independent criticism and contradiction finding | XAI_API_KEY |
| DeepSeek | Technical analysis and remediation proposals | DEEPSEEK_API_KEY |

All providers receive the same bounded task independently and run concurrently. Results remain separate. Missing keys and provider failures are explicit. No majority vote or automatic consensus.

## Read-only GitHub discovery
The new github_reader module reads only the fixed repository `ktg2f7f8f5-boop/EGID0`, and only the approved refs `main` and `crewai/egid0-agent-bootstrap`. It uses a server-side fine-grained token, excludes secret/config files and common generated/dependency directories, applies per-file and total context limits, and skips files matching conservative secret patterns. It refuses truncated tree responses. It has no GitHub write methods. This filter is defense-in-depth and must not be treated as proof that all sensitive content is absent.

## Lifecycle
1. Read-only repository discovery from EGID0.
2. Send the same bounded context to all four providers independently.
3. Produce separate reports preserving evidence, assumptions, changes, tests, risks, unknowns, and dissent.
4. ChatGPT independently reviews reports and Codex's proposed diff.
5. Owner decides separately for every change: approve, modify, or reject.
6. Codex implements approved scope in a dedicated branch only.
7. Inspect actual diff and run build, regression, and security tests.
8. Owner explicitly approves merge and release.

## Runtime
- Python service in agent-runtime/.
- CrewAI Flow validates and coordinates four independent model reviews.
- GET /health reports provider readiness without exposing secrets.
- POST /v1/agent/reviews reviews supplied sanitized context.
- POST /v1/agent/reviews/github discovers bounded EGID0 source and reviews it.
- GET /v1/agent/reviews/{review_id}/audit reads audit metadata.
- POST /v1/agent/reviews/{review_id}/decision records approve/modify/reject.
- API and admin endpoints use separate server-side bearer tokens.
- SQLite stores review metadata and owner decision only, not prompts or full reports.

## Current limitations
- GitHub discovery requires an EGID0-only fine-grained read token in the private runtime environment.
- Live model calls require four separate provider API keys; none is stored in the repository.
- No direct Codex API integration or patch execution is implemented.
- Decision recording never triggers merge, deployment, or platform writes.
- Provider model IDs, account access, privacy, retention, and regional processing require staging verification.

## Security boundaries
1. EGID1 must never be edited.
2. No provider key, agent token, database password, or service-role key in Git or browser variables.
3. No direct Supabase or Storage access for review agents.
4. No general image/video/document uploads; private voice evidence is not sent to models.
5. No customer personal data, bank details, or secrets sent to external providers.
6. No automatic expert approval, booking confirmation, financial action, or listing publication.
7. Human approval is required for every code and operational change.

## Release checklist
- [ ] Four provider keys configured in private staging.
- [ ] GitHub read token scoped to EGID0 only.
- [ ] GitHub discovery paths inspected for leakage.
- [ ] Provider model availability verified per account.
- [ ] Partial failures and dissent preservation tested.
- [ ] API/admin authentication and decision recording tested.
- [ ] Persistent audit volume and restore tested.
- [ ] Provider data-processing terms reviewed.
- [ ] Codex diff independently reviewed against approved scope.
- [ ] Regression, security, and build tests pass.
- [ ] Owner explicitly approves merge/release.
- [ ] EGID1 remains untouched.
