# EGID0 CrewAI Multi-Model Review Architecture

**Status:** Four-provider review and decision-audit bootstrap added on an isolated branch. Not deployed and not connected to live platform data.

## Governance
The platform owner is the sole final decision-maker. CrewAI coordinates; Gemini, Claude, Grok, and DeepSeek provide independent opinions; ChatGPT reviews their reports and Codex diffs; Codex implements only individually approved changes. No model can approve its own proposal or execute consequential actions.

## Provider assignments
| Provider | Assignment | Secret |
|---|---|---|
| Gemini | Repository and architecture analysis | GEMINI_API_KEY |
| Claude | Code quality and architecture review | ANTHROPIC_API_KEY |
| Grok | Independent criticism and contradiction finding | XAI_API_KEY |
| DeepSeek | Technical analysis and remediation proposals | DEEPSEEK_API_KEY |

All providers receive the same bounded task independently and run concurrently. Results remain separate. Missing keys and provider failures are explicit. There is no majority vote or automatic consensus.

## Lifecycle
1. Read-only repository discovery; do not infer unseen file contents.
2. Send the same sanitized context to all four providers.
3. Produce a review packet preserving evidence, assumptions, proposed changes, tests, risks, unknowns, and dissent.
4. ChatGPT independently reviews the reports and Codex's proposed diff.
5. Owner decides separately for every change: approve, modify, or reject.
6. Codex implements approved scope in a dedicated branch only.
7. Inspect actual diff and run build, regression, and security tests.
8. Owner explicitly approves merge and release.

## Runtime
- Python service in agent-runtime/.
- CrewAI Flow validates and coordinates four independent model reviews.
- GET /health reports provider readiness without exposing secrets.
- POST /v1/agent/reviews runs the review and returns a review ID.
- GET /v1/agent/reviews/{review_id}/audit reads audit metadata.
- POST /v1/agent/reviews/{review_id}/decision records approve/modify/reject.
- API and admin endpoints use separate server-side bearer tokens.
- SQLite stores only review ID, timestamp, report digest, status, and decision/reason. It does not persist prompts or reports; production requires a private persistent volume.

## Current limitations
- Automatic GitHub repository discovery is not yet wired into this runtime. Repository content must be supplied by a trusted read-only connector or sanitized review package.
- No direct Codex API integration or patch execution is implemented.
- Decision recording never triggers merge, deployment, or platform writes.
- Provider model IDs and account compatibility require staging verification.
- Provider retention, privacy, regional processing, and source-code sharing terms must be reviewed before non-public code is sent.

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
- [ ] Provider model availability verified per account.
- [ ] Partial failures and dissent preservation tested.
- [ ] API/admin authentication and decision recording tested.
- [ ] Persistent audit volume and restore tested.
- [ ] Provider data-processing terms reviewed.
- [ ] GitHub discovery connector is EGID0-only and read-only.
- [ ] Codex diff independently reviewed against approved scope.
- [ ] Regression, security, and build tests pass.
- [ ] Owner explicitly approves merge/release.
- [ ] EGID1 remains untouched.
