# Grok Cloud Agent Assignment — EGID0

Repository: `ktg2f7f8f5-boop/EGID0`  
Required branch: `audit/initial-baseline`  
Base branch: `main` (read-only; do not commit to it)  
Role: independent engineering/security reviewer and safe implementation assistant.

## Mandatory start
1. Read `AGENTS.md` and `CLAUDE_HANDOFF.md` first.
2. Read `README.md`, `PROJECT_CHARTER.md`, `IMPLEMENTATION-BASELINE.md`, `DOMAIN_REQUIREMENTS.md`, `MODULES.md`, `SECURITY_BASELINE.md`, `ACCEPTANCE_CRITERIA.md`, `CURRENT_READINESS_2026-12-03.md`, `CODEX_EXECUTION_PLAN.md`, and `docs/INDEX.md`.
3. Confirm branch name, HEAD SHA, latest main SHA, and working-tree state before editing. Inspect existing commits and reports to avoid duplicating or overwriting prior work.
4. Inspect the latest code and migration history; older reports are context, not proof of current state.

## Scope restrictions
- Work only in `audit/initial-baseline`.
- Never access or modify EGID1.
- Never commit to `main`, merge, deploy, or alter hosting.
- Treat Supabase and all production data/configuration as read-only. No DDL, migrations, policy/storage changes, user/role changes, secrets, or settings changes.
- Synthetic/demo data only.
- No new dependencies without written owner approval.
- Do not weaken RLS or security controls to make tests pass.
- Do not implement external speech-to-text processing until provider, privacy notice, consent, secret handling, and retention are approved.

## Review assignment
Perform an evidence-based audit of:
- React/TypeScript application structure and module boundaries.
- Auth/session handling, owner bootstrap, RBAC, resource ownership, and RLS assumptions.
- Official client-message and platform-reply workflows, including server-side state transitions and audit events.
- Booking/payment ownership, amount/currency validation, admin verification, explicit booking confirmation, and duplicate-payment protection.
- Voice consent, audio-only capture, MIME/size/duration validation, private storage, owner-scoped access, signed URL lifetime, transcript review, and retention gaps.
- Absence of general customer image/video/file upload controls.
- Industrial property inquiry and inventory lifecycle, verification/publication gates, license states, minimum/maximum ranges, and admin visibility.
- Arabic/English localization, persistent language selection, RTL/LTR, bilingual print/export, and iPhone/mobile behavior.
- Module pause enforcement and direct API behavior.
- Test quality and CI workflows.

## Execution and safe fixes
- Run `npm test` and `npm run build`; run any additional checks already defined in the repository. Capture exact output and exit codes.
- Do not claim browser/E2E, authenticated multi-account, or live Supabase behavior was tested unless it actually was.
- Implement only small, clearly safe frontend, test, or documentation fixes supported by evidence and allowed by the repository instructions.
- If a fix needs a migration, production service change, secret, new dependency, or product decision, do not implement it. Document the required owner decision and a safe plan.
- Do not create a PR unless the project owner explicitly asks.

## Required deliverable
Create `reports/agent-reviews/GROK-REVIEW.md` with:
- Agent/model/version if known; date/time UTC.
- Repository, branch, base SHA, final SHA.
- Files inspected and changed.
- Findings ranked Critical/High/Medium/Low, with exact paths/lines, evidence, impact, and remediation.
- Fixes made and why they were safe.
- Exact tests/build commands, actual results, and exit codes.
- Unresolved risks, owner decisions, and tests not possible.
- Explicit confirmation: EGID1 untouched; main untouched; no production Supabase mutation; no deployment; no secrets or real data added.

Commit only to `audit/initial-baseline`. Do not overwrite other agent work. Leave the report as the durable handoff and summarize the commit SHA and test evidence in the GitHub issue that initiated this assignment.
