# EGID0 — Follow-up Security and Workflow Audit

- Agent/model: ChatGPT GPT-6
- Date: 2026-12-09 (UTC)
- Repository: `ktg2f7f8f5-boop/EGID0`
- Working branch: `audit/initial-baseline`
- Implementation SHA (before this report-only commit): `ef267cdf212491044d5ea13d6a20607af3598a1f`
- Merge base with `main`: `9d93d86885ce4c99d9629bb2b057c7d41693ca1d`
- Branch divergence: audit branch is 62 commits ahead of `main` and 96 commits behind it. Existing PR #27 is draft and GitHub reports it as not mergeable. No merge was attempted.

## Files inspected

`AGENTS.md`, `CLAUDE_HANDOFF.md`, `README.md`, `PROJECT_CHARTER.md`, `IMPLEMENTATION-BASELINE.md`, `DOMAIN_REQUIREMENTS.md`, `DOMAIN-ENTITIES.md`, `MODULES.md`, `SECURITY_BASELINE.md`, `ACCEPTANCE_CRITERIA.md`, `CURRENT_READINESS_2026-12-03.md`, `CODEX_EXECUTION_PLAN.md`, `DECISIONS.md`, `API_CONTRACTS.md`, `remote-database-inventory.md`, `App.tsx`, `RequestMessages.tsx`, `AdminVoiceInbox.tsx`, `VoiceNoteRecorder.tsx`, `supabase.ts`, `tests/security-contracts.test.mjs`, current repository migrations and CI workflows. Read-only inspection also covered the live Supabase catalog, policies, grants, triggers, migration history, storage policies, and Security Advisor findings.

## Findings

### Critical — PostGIS-managed objects remain exposed

Live Security Advisor still reports:
- RLS disabled on `public.spatial_ref_sys`.
- Three `public.st_estimatedextent` overloads remain `SECURITY DEFINER` and executable by `PUBLIC`, `anon`, and `authenticated`.
- PostGIS remains installed in the exposed `public` schema.

Catalog checks confirm the table is owned by `supabase_admin`; the connected role cannot safely perform owner-level remediation. Recorded revoke migrations do not match the effective live ACLs. Do not attempt blind `ALTER TABLE`, extension relocation, or drop/recreate operations. Follow the repository's PostGIS owner-remediation/Supabase Support process and recheck the live ACLs afterward.

### High — Official-reply tables allowed direct writes outside the workflow

Live RLS policies include admin INSERT and UPDATE policies on `official_replies`, plus admin INSERT on `official_reply_events`. Authenticated users have table-level INSERT/UPDATE privileges. This lets a platform administrator write state fields directly rather than being forced through the draft → review → approve → send RPC sequence.

Staged migration:
- `supabase/migrations/20261209220000_egid0_official_reply_rpc_only_writes_v1.sql`
- Removes direct table write grants and write policies, retains authenticated SELECT, and makes the eight existing workflow RPCs controlled `SECURITY DEFINER` functions with `search_path = pg_catalog`. The RPC bodies already explicitly check `auth.uid()` and `private.is_platform_admin()`, validate transitions, and record workflow events.
- UI continues to use RPCs; no direct table-write path was found in `RequestMessages.tsx`.

This migration is staged in Git only. It was not applied to Supabase. It needs isolated-database validation and review before any owner-approved deployment.

### High — Booking confirmation rule was enforced only in the UI

`App.tsx` checks for a verified transfer before calling the booking update, but the live `bookings_admin_update` RLS policy does not itself require a verified payment. The database has no booking trigger enforcing that release gate.

Staged migration:
- `supabase/migrations/20261209221000_egid0_booking_confirmation_verified_payment_guard_v1.sql`
- Adds a SECURITY INVOKER trigger that rejects confirmation unless the booking's summary status is `verified` and a matching verified payment row exists. It locks the matching payment row for the duration of the confirmation transaction.

This migration is staged in Git only. It was not applied to Supabase and has not yet completed CI validation.

### Medium — Voice evidence is private, but lifecycle controls are incomplete

Positive controls confirmed:
- `egid-voice-evidence` is a private bucket.
- Uploads are limited to the user's UID folder; reads are limited to the owner or platform admin.
- The admin UI uses a 60-second signed URL.
- Voice and transcript tables have RLS; voice duration, size and MIME type have database constraints.
- Transcription is manual; no external transcription provider or Edge Function is deployed.

Remaining gaps:
- No voice-record/transcription audit trigger was found.
- No scheduled retention/deletion automation was found, although `retention_status` exists.
- The required auditable access and retention process is not yet demonstrated.

### Medium — Module pause enforcement is not demonstrated

No module registry table or module lifecycle state was found in the live public schema. Existing `system_settings` rows are platform configuration and do not define module-level states. The requirement that paused/planned modules reject direct API calls therefore remains unverified/unimplemented in the inspected schema.

### High release gate — Owner bootstrap and real workflow testing remain pending

Live counts at inspection:
- Auth users: 0
- Platform ownership records: 0
- Privileged platform roles: 0
- Bookings: 0
- Payments: 0
- Voice records: 0

No owner/admin account or real workflow records exist, so authenticated cross-account and role-based end-to-end behavior has not been exercised. Do not create or promote an arbitrary account. Follow the approved verified-owner bootstrap process.

### Migration history drift

The live Supabase migration history contains 25 entries. The active migration directory on this branch contains 9 SQL files. Several live migrations are absent from the branch's active migration directory. This is a material reproducibility problem: do not treat this branch as a clean-install schema baseline or apply a sequence of migrations until the owner reconciles the canonical migration history.

## Positive controls confirmed

- 32 of 33 inspected public tables have RLS enabled; `spatial_ref_sys` is the exception.
- The partial unique index `payments_one_active_booking_transfer` exists for submitted/under-review booking transfers.
- Client payment INSERT policy checks payer identity, exact management-set amount/currency, invoice/booking ownership, and excludes client-supplied verification metadata.
- Expert self-update policy requires pending status and `public_visible = false`; profile trigger prevents a user from changing their own account status.
- General client image/video/file upload is not part of the inspected voice workflow.

## Changes made on audit branch

- Added `supabase/migrations/20261209220000_egid0_official_reply_rpc_only_writes_v1.sql`.
- Added `supabase/migrations/20261209221000_egid0_booking_confirmation_verified_payment_guard_v1.sql`.
- Extended `tests/security-contracts.test.mjs` with contract tests for both staged controls.
- No dependencies added.

## Tests and CI

- GitHub Actions run #468, `EGID0 CI`, passed on commit `19dde2f5622cdb04859dc9102f07ffe87d15172c`. Its workflow executes `npm test` and `npm run build`. This run includes the official-reply RPC-only migration/test, but predates the booking-confirmation migration and its test.
- GitHub Actions run #52, `EGID0 Free Foundation CI`, also passed on that earlier commit.
- No workflow run was returned for the latest implementation commit `ef267cdf212491044d5ea13d6a20607af3598a1f`. Therefore the latest booking-confirmation migration/test is **not CI-verified**.
- No local `npm test` or `npm run build` was run in this environment. Do not describe the latest branch head as fully tested.

## Unresolved risks and owner decisions

1. Coordinate PostGIS remediation with Supabase Support/extension owner; do not make blind schema changes.
2. Reconcile the 25-entry live migration history with the 9-file branch migration directory before isolated replay or deployment.
3. Validate both staged migrations in a disposable/isolated database, then obtain owner approval before any production change.
4. Complete verified owner bootstrap and two-account positive/negative authorization tests.
5. Define and implement voice access audit, retention period, deletion automation and consent evidence.
6. Define module registry/state enforcement and test paused-module direct API denial.
7. Reconcile the divergent audit branch with current `main` through an explicit owner-reviewed integration plan. Do not merge PR #27 in its current state.

## Scope and integrity confirmation

- EGID1 untouched.
- `main` untouched.
- No production Supabase DDL, policy, storage, user, role, secret, or data mutation performed.
- No secrets or real customer data added.
- This is an engineering audit, not a penetration test or production security certification.
