# EGID0 — Repository Agent Instructions

## Scope and safety
- This repository is EGID0 only. Never read from, copy from, modify, or otherwise interact with EGID1.
- Work only on `audit/initial-baseline` unless the project owner explicitly authorizes another EGID0 branch.
- Never commit to `main`, merge, deploy, or change production infrastructure.
- Treat Supabase as read-only during audit. Do not apply migrations, alter schemas/policies, change users/roles, storage, secrets, or project settings.
- Use synthetic/demo data only. Never introduce real personal, identity, payment, credential, or confidential data.
- Do not add dependencies without explaining why and obtaining approval.
- Do not claim a test passed unless you ran it and captured its actual output.

## Required project context
Read `CLAUDE_HANDOFF.md` and all project reference documents it names before implementation. Preserve the accepted requirements recorded there, including Arabic/English UI and bilingual exports, client text/voice input with transcript plus protected original audio, written-only formal platform replies with approval gate, no public client image/video/general-file uploads, admin-controlled visibility, licensing states, min/max area, and server-side authorization/RLS.

## Execution protocol
1. Record current branch, HEAD SHA, working tree state, runtime versions.
2. Read the project charter, baseline, domain requirements, modules, security baseline, acceptance criteria, and readiness/ execution plans if present.
3. Audit architecture, auth, authorization, RLS, ownership isolation, official reply approval, payment idempotency, audio access, upload surfaces, bilingual/RTL behavior, exports, and mobile layout.
4. Separate confirmed defects from hypotheses and external managed-service advisories.
5. Make only safe, scoped code/test/documentation changes on this branch.
6. Run available tests, lint/typecheck, and production build. Record exact commands, exit codes, and concise output.
7. Review the final diff for secrets, data leakage, unintended scope, and regressions.
8. Commit changes to this branch only.
9. Write a dated report under `reports/agent-reviews/` (create the directory if needed) using the template below.
10. Leave a GitHub issue/PR comment or a clear report link for the project owner. Do not merge.

## Required report format
- Agent and model/version (if known)
- Date/time (UTC)
- Repository, branch, base SHA, final SHA
- Files inspected and changed
- Findings: severity, evidence (file/line), impact, recommendation
- Fixes made
- Tests: exact command, pass/fail, exit code
- Unresolved risks and owner decisions needed
- Confirmation: EGID1 untouched; main untouched; no production Supabase mutation; no secrets or real data added

If a required document or command is unavailable, say so explicitly. Never fabricate evidence or test results.
