# EGID0 — Continued repository review

- Date: 2026-12-07 (UTC)
- Repository: `ktg2f7f8f5-boop/EGID0`
- Branch inspected: `audit/initial-baseline`
- Base HEAD SHA: not exposed by the available GitHub read operation; file/blob SHAs are recorded in the review context.
- Scope: documentation and source review only. PostGIS/GIS implementation is deferred by the project owner's current instruction.
- EGID1: not accessed.

## Summary

The review continued against the authorized EGID0 branch. No application source, SQL migration, Supabase setting, user, role, storage policy, secret, or production resource was changed. No test or build command was executed in this session; therefore no test/build pass is claimed.

The application has a distinct official-reply workflow in `RequestMessages.tsx` backed by `official_replies` and RPC transitions. This is not a wholly missing feature. However, the migration inventory and a legacy direct-message policy need reconciliation before the approval gate can be considered fully verified.

## Files inspected

- `AGENTS.md`
- `AI_WORK_PROTOCOL.md`
- `CLAUDE_HANDOFF.md`
- `CODEX_EXECUTION_PLAN.md`
- `SECURITY_BASELINE.md`
- `README.md`
- `PROJECT_CHARTER.md`
- `IMPLEMENTATION-BASELINE.md`
- `DOMAIN_REQUIREMENTS.md`
- `MODULES.md`
- `DECISIONS.md`
- `ACCEPTANCE_CRITERIA.md`
- `CURRENT_READINESS_2026-12-03.md`
- `docs/PROJECT_STRUCTURE_AND_RELEASE_GATES.md`
- `POSTGIS_OWNER_REMEDIATION.md`
- `package.json`
- `.github/workflows/ci.yml`
- `.github/workflows/pages.yml`
- `App.tsx`
- `RequestMessages.tsx`
- `VoiceNoteRecorder.tsx`
- `AdminVoiceInbox.tsx`
- `supabase.ts`
- `tests/security-contracts.test.mjs`
- `supabase/migrations/20261203214102_egid0_official_reply_approval_gate_v2.sql`
- `supabase/migrations/20261203214208_egid0_request_realtime_publication_v1.sql`
- `supabase/migrations/20261203214209_egid0_official_reply_rpc_invoker_hardening_v1.sql`
- `supabase/migrations/20261203220000_egid0_official_replies_and_active_payment_guard_v1.sql`

## Findings

### Medium — migration inventory and payment-guard history are inconsistent

Evidence:
- `docs/PROJECT_STRUCTURE_AND_RELEASE_GATES.md` lists applied versions `20261203214102`, `20261203214208`, and `20261203214209`.
- `CURRENT_READINESS_2026-12-03.md` contains a follow-up note naming `20261203203610` as applied.
- `tests/security-contracts.test.mjs` reads `20261203220000_egid0_official_replies_and_active_payment_guard_v1.sql` for the active-payment unique index.
- The inspected branch contains the `20261203220000` file, while the referenced `20261203203610` file was not found at that path on this branch.

Impact: the repository's migration narrative does not provide one unambiguous, verified applied-state record. A source-level test that reads a migration file does not prove that migration is present in the live database.

Recommendation: inspect Supabase migration history read-only, reconcile the exact applied versions against the branch, then update the documentation and tests to one canonical history. Do not replay migrations or mutate the live database during this step.

### High — possible bypass of the separate official-reply approval workflow

Evidence:
- `20261203214102_egid0_official_reply_approval_gate_v2.sql` creates a separate `official_replies` workflow and a client-only insert policy for inbound `messages`.
- `20261203214209_egid0_official_reply_rpc_invoker_hardening_v1.sql` constrains official-reply writes through admin-only RLS policies and SECURITY INVOKER RPCs.
- `20261203220000_egid0_official_replies_and_active_payment_guard_v1.sql` creates `messages_admin_reply_create`, allowing an authenticated platform admin to insert directly into `public.messages`.
- `RequestMessages.tsx` uses `official_replies` RPCs for the admin reply flow; its ordinary `messages` insert is the client inbound path.

Impact: if the `20261203220000` policy is applied, an admin with direct API access may insert a message outside the author/reviewer/approver/sender state machine. The client thread also renders non-own messages as “Client”, so such a row may be misattributed in the UI. This is a potential workflow bypass, not a confirmed live exploit; live migration state was not checked.

Recommendation: verify whether this policy exists in live `pg_policies` and establish whether any admin workflow still depends on it. If present and unnecessary, prepare a reviewed migration to remove the direct admin INSERT route and keep official outbound communication exclusively in `official_replies`. Do not alter production from this audit.

### Medium — current contract tests do not replace runtime authorization tests

Evidence:
- `tests/security-contracts.test.mjs` primarily asserts source text and SQL definitions.
- `CURRENT_READINESS_2026-12-03.md` records zero Auth users and says distinct-account workflows were not exercised.
- The CI workflow runs `npm test` and `npm run build`; those checks do not by themselves prove cross-account RLS behavior.

Impact: source contracts can catch accidental removal of expected patterns but cannot prove that Postgres policies, RPC permissions, storage access, Realtime subscriptions, or UI transitions behave correctly for distinct identities.

Recommendation: create an isolated EGID0 test environment with synthetic client, author, reviewer, approver, and unrelated-user accounts. Add positive and negative database/API tests for ownership isolation, official reply transitions, payment duplication, and voice access.

### Low — voice upload cleanup can leave an orphaned object

Evidence:
- `VoiceNoteRecorder.tsx` uploads the audio object, then inserts its `voice_records` row. If row insertion fails, it attempts object removal but does not inspect the removal result.
- The readiness notes state that retention automation and orphan cleanup are not complete.

Impact: a failed cleanup could leave an unreferenced private object consuming storage. This does not make the object public, but it creates a lifecycle/retention gap.

Recommendation: add an idempotent server-side cleanup/reconciliation process and test upload-success/row-failure/object-delete-failure cases before production voice use.

## Confirmed positive controls in inspected source

- Browser Supabase client reads only `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`; no service-role key is referenced in `supabase.ts`.
- Client message UI is text-only and request-scoped.
- Official replies are separately represented and filtered to `sent` for the client view.
- Official-reply RPC hardening changes the functions to SECURITY INVOKER, pins `search_path` to `pg_catalog`, and uses admin-only table policies.
- Voice recording uses a private bucket name, UID-prefixed object paths, audio-only MIME allowlist, and client-side duration/size limits. Server-side storage/RLS enforcement still requires live verification.
- CI includes `npm test` and `npm run build`; this review did not execute either command.

## Deferred by owner instruction

- Do not delete, disable, relocate, or modify PostGIS.
- Do not spend implementation time on `spatial_ref_sys`, `ST_EstimatedExtent`, GIS maps, or spatial analytics in this phase.
- Use structured text location fields (governorate, city, industrial zone, plot) for current industrial brokerage workflows.
- Keep PostGIS findings documented as deferred; do not treat them as remediated.

## Next execution order

1. Read-only verification of live migration history and the `messages_admin_reply_create` policy.
2. Reconcile migration documentation and the active-payment guard test with the verified applied state.
3. Remove the possible direct-message bypass only through a reviewed, branch-only change after confirming the intended design and test coverage.
4. Add integration/RLS tests using synthetic accounts in an isolated environment.
5. Verify voice storage policies and implement orphan cleanup/retention controls.
6. Run `npm test` and `npm run build` in a reproducible checkout; record exact output and exit codes.
7. Re-review the diff and prepare a branch-only commit. No merge or deployment.

## Integrity statement

- EGID1 was not accessed or modified.
- No `main` branch changes were made.
- No Supabase live mutation was made.
- No secrets or real customer data were added.
- No tests/builds are claimed as passed.
