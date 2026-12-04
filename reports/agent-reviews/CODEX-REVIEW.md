# EGID0 — Codex Independent Audit (Initial Pass)

**Date:** 2026-12-04  
**Repository:** `ktg2f7f8f5-boop/EGID0`  
**Branch:** `audit/initial-baseline`  
**Audited base SHA:** `7c2482edfc9692cf010dec8e4fb7a783c7f8ac29`  
**Scope:** Repository source and documentation review only. No application code, database, storage, secrets, hosting, or deployment changes.

## Executive result

EGID0 has meaningful implementation beyond a static prototype: React/TypeScript/Vite application, Supabase Auth integration, industrial-property workflows, request messaging, approval-gated official replies, private audio capture, and automated source-contract tests. The official-reply workflow is materially more complete than the older initial security review describes.

This pass does **not** certify production readiness. The current engineering audit still records owner-controlled PostGIS findings, no verified platform-owner bootstrap, no authenticated multi-account runtime testing, incomplete voice retention/deletion controls, and incomplete bilingual export verification. These are release gates, not cosmetic issues.

The canonical `docs/ENGINEERING_AUDIT_2026-12-03.md` is stale relative to repository history: it cites main SHA `65e3779...`, while the repository's latest main commit observed during this pass is merge commit `7d75e9998aaa6dfd33e3d705eb07f627ce82b639`. Reconcile the audit's baseline before using it as a current status document.

## Findings

### Critical — PostGIS extension-owned objects remain a production security blocker

**Evidence:** `docs/ENGINEERING_AUDIT_2026-12-03.md`, lines 44–59; `docs/EGID0_DATABASE_SECURITY_REVIEW_2026-12-03.md`, sections 1, 2, 9, and 10.

The current engineering record reports RLS disabled on `public.spatial_ref_sys`, three `ST_EstimatedExtent` SECURITY DEFINER overloads still executable by client roles, and PostGIS installed in `public`. It also records that the objects are owned by `supabase_admin` and that attempted revocations from the connected role did not remediate the ACLs.

**Impact:** Do not expose real customer or production workflows until the extension-owner/Supabase Support remediation is completed and independently verified. This audit did not connect to or query Supabase.

**Recommendation:** Obtain supported owner-level remediation, then verify effective privileges, raw ACLs, RLS behavior, PostGIS smoke tests, and a fresh Security Advisor result. Do not run improvised ALTER/REVOKE/DROP or extension relocation.

### High — Platform-owner bootstrap and multi-account authorization remain unverified

**Evidence:** `docs/ENGINEERING_AUDIT_2026-12-03.md`, lines 36–40 and 61–66; `App.tsx`, lines 103–129.

The readiness record says there are zero Auth users and no verified owner record. The UI derives admin visibility from client-side lookups to `platform_ownership` and `user_roles`; this is acceptable only as a presentation gate, not as the authorization boundary. The database policies and server-side checks must remain authoritative.

**Impact:** There is no demonstrated owner bootstrap path or runtime evidence that unrelated users cannot access another customer's requests, projects, voice records, or privileged actions.

**Recommendation:** Use the documented controlled owner-grant process. In an isolated EGID0 environment, test at least owner, admin, author, reviewer, approver, client A, client B, and unrelated user identities. Include positive and negative direct API/RLS tests. Do not create or promote a user in this audit.

### High — Voice evidence retention, deletion, and access auditing are incomplete

**Evidence:** `VoiceNoteRecorder.tsx`, lines 13, 54–60, 100–125; `AdminVoiceInbox.tsx`, lines 39–72 and 78–100; `docs/ENGINEERING_AUDIT_2026-12-03.md`, lines 68–73.

The client recorder enforces an audio MIME allowlist, 25 MB maximum, and 15-minute maximum before upload. It writes to the private voice bucket under a user-specific folder. Admin playback requests a 60-second signed URL. These are useful controls, but they do not establish server-side content validation, retention scheduling, deletion, orphan cleanup, or audit logging for every recording access.

**Impact:** Voice evidence remains unsuitable for production intake until its full lifecycle is implemented and tested.

**Recommendation:** Keep the current test-only/manual transcription mode. Design retention/deletion, access-event auditing, orphan cleanup, consent/version capture, server-side validation, and signed-URL expiry tests before enabling production use or an external transcription provider.

### Medium — Bilingual export and device QA are not complete

**Evidence:** `README.md` states that final bilingual document export is not complete; `docs/ENGINEERING_AUDIT_2026-12-03.md`, lines 75–83 and 93–103; `App.tsx`, line 619 and print controls.

The app has language switching and print-oriented output, but the project's own readiness record still lists full bilingual print/export QA on iPhone and desktop as pending.

**Impact:** A print button or browser print dialog does not by itself prove that every module produces a complete Arabic-English document with correct mixed-direction text, numbers, dates, and source/translation provenance.

**Recommendation:** Build a module-by-module export acceptance matrix and test Arabic-only, English-only, mixed-language names, long text, numbers, dates, page breaks, and RTL/LTR output on iPhone and desktop.

### Medium — Current automated tests are source-contract checks, not runtime security tests

**Evidence:** `tests/security-contracts.test.mjs`, lines 1–5 and 7–73, 75–140, 142–175.

The test suite reads source and SQL files and checks for expected strings, policies, function names, and configuration. These checks are useful regression guards, but they do not execute PostgreSQL policies, authenticate distinct users, exercise Storage authorization, or validate the full UI workflow.

**Impact:** A passing test suite can coexist with runtime RLS, workflow, Storage, or browser defects.

**Recommendation:** Retain the fast source-contract tests, but add isolated-database integration tests and browser-level tests. Include direct negative tests for cross-user IDs, paused modules, non-admin RPC calls, unapproved reply delivery, duplicate payment submissions, voice object path spoofing, and signed URL expiry.

### Low — Repository status documentation needs synchronization

**Evidence:** `docs/ENGINEERING_AUDIT_2026-12-03.md`, line 6, compared with the latest main commit observed at `7d75e9998aaa6dfd33e3d705eb07f627ce82b639`.

The current audit document names an older main SHA and predates later repository history. The branch under review remains at `7c2482edfc9692cf010dec8e4fb7a783c7f8ac29`.

**Recommendation:** After the current branch work is reconciled with main through an explicitly reviewed process, update the canonical audit date, branch/base SHAs, migration status, CI evidence, and outstanding release gates. No merge or branch update was performed here.

## Positive controls verified in source

- `supabase.ts` uses only the browser publishable key; it explicitly states that RLS is the authorization boundary.
- `RequestMessages.tsx` sends client messages with request ID and authenticated user ID and uses separate RPC calls for official replies.
- `20261203214102_egid0_official_reply_approval_gate_v2.sql` defines separate official-reply records, author/reviewer/approver fields, distinct status transitions, and event records.
- `20261203214209_egid0_official_reply_rpc_invoker_hardening_v1.sql` changes the eight official-reply RPCs to SECURITY INVOKER, pins `search_path`, and applies admin-only RLS write policies.
- The voice UI requests short-lived signed playback URLs and labels transcripts as awaiting review until explicitly saved as reviewed.
- The app's connected-backend initial state does not seed demo experts/services/properties into the live-connected UI, according to the existing source-contract tests.

These are source-level observations, not independent runtime validation.

## Commands and test results

| Command | Result |
|---|---|
| `npm test` | Not run: no checked-out local working tree/runtime is exposed through the GitHub connector in this session. |
| `npm run build` | Not run for the same reason. |
| GitHub Actions status for audited branch SHA | No commit status entries were returned for `7c2482e...`. |
| Supabase authenticated/RLS/Storage tests | Not run; live database access is explicitly prohibited by the repository work order. |
| Browser/iPhone QA | Not run. |

No test or build is claimed as passing in this audit.

## Files inspected

`AGENTS.md`, `AI_WORK_PROTOCOL.md`, `CLAUDE_HANDOFF.md`, `GROK_CODEX_HANDOFF.md`, `docs/GROK_AGENT_TASK.md`, `README.md`, `PROJECT_CHARTER.md`, `IMPLEMENTATION-BASELINE.md`, `DOMAIN_REQUIREMENTS.md`, `MODULES.md`, `SECURITY_BASELINE.md`, `ACCEPTANCE_CRITERIA.md`, `CODEX_EXECUTION_PLAN.md`, `CURRENT_READINESS_2026-12-03.md`, `docs/INDEX.md`, `docs/ENGINEERING_AUDIT_2026-12-03.md`, `docs/EGID0_DATABASE_SECURITY_REVIEW_2026-12-03.md`, `App.tsx`, `RequestMessages.tsx`, `AdminVoiceInbox.tsx`, `VoiceNoteRecorder.tsx`, `supabase.ts`, `password-policy.mjs`, `package.json`, `tests/security-contracts.test.mjs`, and the two official-reply migrations named above.

## Changes made

Only this audit report is added. No application source, SQL migration, test, dependency, environment variable, secret, storage policy, or database object was changed.

## Required next steps (priority order)

1. Resolve the PostGIS owner-level findings through Supabase Support/authorized extension ownership and verify the result.
2. Establish the platform owner through the controlled process; then complete isolated multi-account RLS and RPC tests.
3. Complete voice retention, deletion, access audit, and orphan cleanup; keep third-party transcription disabled until approved.
4. Add runtime integration tests for messaging, booking/payment, and voice access.
5. Complete bilingual exports and iPhone/desktop QA.
6. Synchronize the canonical engineering audit with the actual main/branch SHAs and latest CI run evidence.
7. Obtain an independent penetration test and backup-restore evidence before production consideration.

## Scope confirmation

- EGID1: not accessed or modified.
- `main`: not modified.
- `audit/initial-baseline`: only this report is added.
- Supabase: not accessed or modified.
- Hosting/deployment: not accessed or changed.
- Secrets or real customer data: none added.
- Grok: no Grok execution is claimed; Issue #17 had no comments at the time of this audit.
