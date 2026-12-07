# EGID0 — Continued repository and live-state review

- Date: 2026-12-07 (UTC)
- Repository: `ktg2f7f8f5-boop/EGID0`
- Branch inspected: `audit/initial-baseline`
- Branch HEAD SHA at this report revision: to be confirmed after the report commit.
- Report commit: `5b89e110fd6949eeece0b721877d0b16ffdee155` (this report's initial commit; current revision will have a new SHA).
- Scope: EGID0 only. PostGIS/GIS implementation is deferred by the owner's current instruction.
- EGID1: not accessed.

## Summary

A read-only review was performed against the authorized branch and the live EGID0 Supabase project. The live project reports `ACTIVE_HEALTHY`. The live migration history and selected RLS policies were queried without making database changes.

The earlier concern about a live admin direct-message bypass is **not confirmed**: the live `messages` table has only the client-owned INSERT policy, and no `messages_admin_reply_create` policy. The legacy `20261203220000` migration file exists on the inspected branch but is not in the live migration history. The separate `official_replies` approval workflow is present in the live policy set.

The original migration files for live versions `20261203203610` and `20261203204114` were recovered byte-for-byte from the read-only reference branch `fix/egid0-message-insert-approval-boundary` and restored to `audit/initial-baseline`. Their source blobs were `35a78d09baf099f8ff5361bd54fd6aba284f7c2f` and `f01a432e8cbcb27e1338ffbdf9c760e6a642086e`. The restored sequence documents that the temporary admin message INSERT policy is dropped by the next applied migration, leaving client-owner-only inbound messages. The branch also contains later, unapplied migrations `20261203220000` and `20261203225000`; these overlap with the restored versions, and `20261203225000` introduces a combined client/admin message INSERT policy. These later files remain quarantined as unresolved branch drift and must not be applied.

No application runtime code or live database schema was changed. Two authoritative, already-applied migration source files were restored to the audit branch without altering their SQL contents. The security contract test was updated to assert the canonical migration sequence and payment index source. Release documentation was updated to list the two earlier applied migrations and explicitly flag the later duplicate/unapplied files. No live Supabase setting, user, role, storage policy, secret, or production resource was changed. GitHub Actions CI for this report commit completed successfully (run `47728849208`, job `146333297884`). Its `npm test` step passed all 26 tests (0 failed), and `npm run build` completed TypeScript checking plus Vite production build successfully. These are repository-level checks, not authenticated multi-account RLS tests.

## Files inspected

- `AGENTS.md`, `AI_WORK_PROTOCOL.md`, `CLAUDE_HANDOFF.md`, `CODEX_EXECUTION_PLAN.md`
- `SECURITY_BASELINE.md`, `README.md`, `PROJECT_CHARTER.md`, `IMPLEMENTATION-BASELINE.md`
- `DOMAIN_REQUIREMENTS.md`, `MODULES.md`, `DECISIONS.md`, `ACCEPTANCE_CRITERIA.md`
- `CURRENT_READINESS_2026-12-03.md`, `docs/PROJECT_STRUCTURE_AND_RELEASE_GATES.md`, `POSTGIS_OWNER_REMEDIATION.md`
- `package.json`, `.github/workflows/ci.yml`, `.github/workflows/pages.yml`
- `App.tsx`, `RequestMessages.tsx`, `VoiceNoteRecorder.tsx`, `AdminVoiceInbox.tsx`, `supabase.ts`
- `tests/security-contracts.test.mjs`
- `supabase/migrations/20261203214102_egid0_official_reply_approval_gate_v2.sql`
- `supabase/migrations/20261203214208_egid0_request_realtime_publication_v1.sql`
- `supabase/migrations/20261203214209_egid0_official_reply_rpc_invoker_hardening_v1.sql`
- `supabase/migrations/20261203203610_egid0_official_replies_and_active_payment_guard_v1.sql` (restored from reference branch)
- `supabase/migrations/20261203204114_egid0_consolidate_message_insert_policy_v1.sql` (restored from reference branch)
- `supabase/migrations/20261203220000_egid0_official_replies_and_active_payment_guard_v1.sql`
- `supabase/migrations/20261203225000_egid0_consolidate_message_insert_policy_v1.sql`

## Live Supabase checks (read-only)

Project: `pijmlbzwbwldsqdsgrsx` / EGID0.

The live migration history includes, among others:
- `20261203203610` — `egid0_official_replies_and_active_payment_guard_v1`
- `20261203204114` — `egid0_consolidate_message_insert_policy_v1`
- `20261203214102` — `egid0_official_reply_approval_gate_v2`
- `20261203214208` — `egid0_request_realtime_publication_v1`
- `20261203214209` — `egid0_official_reply_rpc_invoker_hardening_v1`

The later branch file migration `20261203220000` was **not** in the returned live migration list.

Live RLS policy query for `messages`, `official_replies`, `official_reply_events`, and `payments` showed:
- `messages_client_create`: authenticated client inserts require `sender_user_id = auth.uid()` and ownership of the linked service request.
- No `messages_admin_reply_create` policy was present.
- `official_replies_admin_insert` and `official_replies_admin_update` are admin-gated.
- Client visibility of official replies is limited to rows with `status = 'sent'` and the requester's ownership.
- `official_reply_events` insert/read policies are admin-gated.

A read-only index query confirmed the live partial unique index:
`payments_one_active_booking_transfer` on `public.payments(booking_id)`, limited to non-null booking IDs in `submitted` or `under_review` states.

No SQL writes, migrations, policy changes, or other Supabase mutations were performed.

## Findings

### Medium — repository migration drift; reconcile before migration work

Evidence:
- The live migration history contains `20261203203610` and `20261203204114`.
- Those exact migration files were not found at the corresponding paths on `audit/initial-baseline`.
- The inspected branch contains `20261203220000_egid0_official_replies_and_active_payment_guard_v1.sql`, but that version was not present in the live migration history.
- `tests/security-contracts.test.mjs` reads the branch's `20261203220000` file for the payment unique index.
- `docs/PROJECT_STRUCTURE_AND_RELEASE_GATES.md` lists only a subset of the live applied migration history.

Impact: tests and documentation on this branch are not aligned with the live applied migration ledger. A source-string test against an unapplied migration file does not verify the live schema.

Status: the two missing original files are now restored on `audit/initial-baseline`; `tests/security-contracts.test.mjs` now checks the original payment-guard migration and the owner-only consolidation sequence. `docs/PROJECT_STRUCTURE_AND_RELEASE_GATES.md` now records all five live-applied versions observed in the audit. Remaining action: review and remove or supersede the two unapplied later duplicate migration files only after their provenance and intended role are established. Do not replay or reapply any live migration.

### Unresolved branch artifact — later combined message policy

The unapplied `20261203225000` migration creates `messages_scoped_create` and explicitly allows `private.is_platform_admin()` alongside request ownership. This differs from the live policy state and the restored applied migration `20261203204114`. It is not evidence of a live bypass, but it is a release-blocking branch artifact until reconciled. The earlier `20261203220000` also reintroduces a standalone admin INSERT policy. Neither later migration was applied to Supabase during this work.

## Not confirmed — legacy direct-message bypass

The branch's `20261203220000` file defines `messages_admin_reply_create`, but the live policy query returned no such policy and the live migration list did not include that migration. Therefore, this is a stale/unused branch artifact in the current evidence, not a confirmed live bypass. Do not remove or alter a live policy based on this file alone; reconcile the branch migration history first.

### Medium — contract tests do not replace runtime authorization tests

Evidence:
- `tests/security-contracts.test.mjs` primarily asserts source text and SQL definitions.
- `CURRENT_READINESS_2026-12-03.md` records zero Auth users at the time of that audit and says distinct-account workflows were not exercised.
- CI runs `npm test` and `npm run build`; these checks alone do not prove cross-account RLS behavior.
- The current live policy query is metadata inspection, not a two-account access test.

Impact: source contracts catch regressions in expected patterns but do not prove that RLS, RPC permissions, storage access, Realtime, or workflow transitions behave correctly for distinct identities.

Recommendation: use an isolated EGID0 test environment with synthetic client, author, reviewer, approver, and unrelated-user accounts. Add positive and negative integration tests for ownership isolation, reply transitions, payment duplication, and voice access.

### Low — voice upload cleanup can leave an orphaned object

Evidence:
- `VoiceNoteRecorder.tsx` uploads the audio object, then inserts its `voice_records` row. If row insertion fails, it attempts object removal but does not inspect the removal result.
- Readiness notes state that retention automation and orphan cleanup are not complete.

Impact: failed cleanup could leave an unreferenced private object. This is a lifecycle/retention gap, not evidence of public exposure.

Recommendation: add idempotent server-side cleanup/reconciliation and test upload-success/row-failure/object-delete-failure cases before production voice use.

## Confirmed positive controls

- Browser Supabase client reads only `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`; no service-role key is referenced in `supabase.ts`.
- Client message UI is text-only and request-scoped.
- Official replies are separately represented and filtered to `sent` for client visibility.
- Official-reply RPC hardening changes functions to SECURITY INVOKER, pins `search_path` to `pg_catalog`, and uses admin-only table policies.
- Live policy metadata matches the intended split between client inbound messages and admin-managed official replies.
- The live active-payment partial unique index exists.
- Voice recording uses a private bucket name, UID-prefixed object paths, audio-only MIME allowlist, and client-side duration/size limits. Server-side storage/RLS behavior still needs identity-based tests.
- CI includes `npm test` and `npm run build`. On report commit `caa3515d26dbeda0713a585e55ff91f0f05e717e`, GitHub Actions run `47728849208` completed successfully: 26/26 tests passed, TypeScript check passed, and Vite build completed. This CI run does not exercise live multi-account RLS.

## Deferred by owner instruction

- Do not delete, disable, relocate, or modify PostGIS.
- Do not spend implementation time on `spatial_ref_sys`, `ST_EstimatedExtent`, GIS maps, or spatial analytics in this phase.
- Use structured text location fields (governorate, city, industrial zone, plot) for current industrial brokerage workflows.
- Keep PostGIS findings documented as deferred; do not claim them remediated.

## Next execution order

1. Review provenance and disposition of unapplied duplicate migrations `20261203220000` and `20261203225000`; do not replay anything.
2. Run the updated security contract suite and build on the latest audit branch commit.
3. Add isolated, synthetic-account integration tests for RLS, official-reply transitions, payment idempotency, and voice access.
4. Add voice orphan cleanup/retention controls.
5. Extend tests to validate the authoritative live migration lineage without inventing or replaying missing SQL.
6. Run the existing and expanded test suite in CI; record exact outputs. The current 26-test suite and build already pass on this report commit.
7. Review the final diff and prepare only a branch-scoped commit. No merge or deployment.

## Integrity statement

- EGID1 was not accessed or modified.
- No `main` branch changes were made.
- No live Supabase mutation was made.
- No secrets or real customer data were added.
- The previously verified CI run `47728849208` passed 26/26 tests and the TypeScript/Vite build on its recorded earlier commit. Push-triggered runs for the latest branch commits were observed as cancelled during rapid sequential commits; no successful CI result is claimed for the newly updated test file until a non-cancelled run completes.


## Execution addendum — 2026-12-07

- The branch-scoped execution plan was added at `reports/ai/2026-12-07-active-execution-plan.md`. It explicitly keeps development moving while final hosting and domain selection are deferred.
- GitHub Actions run `47729170255` completed successfully on commit `209620773367ccc11f085542a83b2cbeab8fc7b2`; job `146334321497` succeeded. The workflow completed the frontend/security test step and TypeScript/Vite build step. This does not constitute live multi-account RLS verification.
- The two unapplied migration variants were copied byte-for-byte to `docs/archive/unapplied-migration-drift/` and removed from the active `supabase/migrations/` directory. The original contents are retained for audit; neither file was applied to Supabase.
- A regression test now asserts that these two unapplied variants remain outside the active migration directory and that the archived copies retain the admin-policy signatures that caused the drift.
- Release-gate documentation now describes the quarantine. No Supabase writes, hosting changes, DNS changes, deployment, merge, or `main`/EGID1 changes occurred.
- Next: validate the new regression test in a non-cancelled workflow run, then continue the industrial brokerage MVP and isolated identity-based test plan.


## CI verification after migration quarantine

- Latest verified branch commit at test time: `9a7182bcd21e937050ae110f10f7a867e140f27f`.
- GitHub Actions run: `47729485033` — completed successfully.
- Job: `146335338952` — completed successfully.
- `npm test`: 28 passed, 0 failed.
- `npm run build`: passed; TypeScript project build and Vite production bundle completed (`vite build` reported `built in 1.18s`).
- This remains source-contract and frontend build evidence only. No live RLS multi-identity test, Supabase mutation, production deployment, or hosting/domain activation occurred.
