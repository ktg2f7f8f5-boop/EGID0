# Claude Code Handoff — EGID0 Initial Engineering Audit

## Repository and branch
- Repository: ktg2f7f8f5-boop/EGID0
- Work only on branch: audit/initial-baseline
- Base branch: main
- Never modify EGID1 or any other repository.
- Do not push directly to main. Prepare a reviewable commit/PR only on the audit branch.

## Role
Act as the implementation engineer. ChatGPT is coordinating architecture and will independently review your findings and diffs. The project owner makes final decisions on business rules and production release.

## First action: inspect before changing
Read these files first:
- README.md
- PROJECT_CHARTER.md
- IMPLEMENTATION-BASELINE.md
- DOMAIN_REQUIREMENTS.md
- MODULES.md
- SECURITY_BASELINE.md
- ACCEPTANCE_CRITERIA.md
- CURRENT_READINESS_2026-12-03.md
- CODEX_EXECUTION_PLAN.md
- package.json and all current CI workflows

Inspect the current branch and latest main commit. Reconcile documentation with the actual code and live migration history; do not assume old readiness notes are still current.

## Current technical baseline
- React 19, TypeScript 5.9, Vite 7, Supabase JS v2.
- Node built-in test runner: npm test
- Production build/typecheck: npm run build
- Supabase project ref: pijmlbzwbwldsqdsgrsx (read-only inspection only for this task)
- Main branch CI has recently passed; independently verify the latest branch status and report exact commit SHA and run URL.

## Non-negotiable scope and safety
1. EGID0 only. EGID1 is explicitly out of scope.
2. Synthetic/demo data only. Never introduce real personal, identity, contact, payment, or customer data.
3. Do not expose service-role keys, secrets, or privileged database credentials in browser code or repository files.
4. No customer-facing general file, image, or video uploads. Audio is a separately restricted, private evidence workflow; do not broaden it.
5. Arabic and English must work throughout; active language controls RTL/LTR. Bilingual Arabic-English print/export is the default requirement.
6. Admin/owner access must be enforced server-side and by RLS, never by hiding UI alone.
7. Official platform replies must remain draft/review/approve/send controlled, with distinct actors and audit events.
8. Do not run production DDL, apply Supabase migrations, modify storage policies, create users, grant roles, or change live data.
9. Do not attempt to fix PostGIS ownership/extension findings with blind ALTER/DROP/relocation. They require owner/Supabase Support coordination.
10. Do not add dependencies without documenting the need and asking for approval.

## Required work in this branch
A. Perform a read-only architecture/code/security review of the current implementation.
B. Inspect App.tsx, RequestMessages.tsx, AdminVoiceInbox.tsx, VoiceNoteRecorder.tsx, supabase.ts, all current migrations, and tests.
C. Verify auth, admin/owner bootstrap, request ownership, cross-account access, official reply state transitions, payment duplication guard, audio access, and module pause enforcement.
D. Verify no public file/image/video upload path exists, and that audio remains private and restricted.
E. Review Arabic/English switching, RTL/LTR, bilingual print/export, and iPhone-sized responsive behavior.
F. Check tests for meaningful assertions rather than brittle source-string-only checks. Add focused tests only where justified.
G. Run npm test and npm run build; report exact commands and outputs. Do not claim a test passed unless you ran it.
H. Produce a prioritized report: critical/high/medium/low, evidence (file and line), risk, recommended fix, and whether the fix is safe to implement without live DB changes.
I. Implement only safe, clearly in-scope frontend/test/documentation fixes on this branch. For each change, explain why and add/adjust tests. Leave all live Supabase remediation and business-rule decisions untouched.

## Deliverables
- A concise audit report with evidence and severity.
- A list of changed files and rationale.
- Exact test/build results.
- Known unresolved risks and required owner decisions.
- A commit on audit/initial-baseline only; do not merge it.
