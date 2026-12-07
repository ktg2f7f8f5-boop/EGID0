# Brokerage case assignment — implementation note

Date: 2026-12-07
Repository: `ktg2f7f8f5-boop/EGID0`
Base: `main`
Branch: `feature/brokerage-case-assignment-20261207`

## Change
- Added an owner/admin-only assignment control to each brokerage case in the administration workspace.
- The target must be an existing platform owner (present in `platform_ownership`) or have an explicit `platform_owner` / `platform_admin` row in `user_roles`.
- Target IDs are validated as UUIDs before any write.
- Assignment uses compare-and-set against the currently loaded `assigned_to` value, including an explicit NULL comparison for unassigned cases. A stale concurrent update returns a conflict notice instead of silently overwriting.
- The UI updates the local case row only after the database confirms the write.

## Scope and safety
- Uses the existing `brokerage_cases.assigned_to` column; no migration or schema change was added.
- No live Supabase write, user/role creation, secrets, seed data, or real customer data was used.
- EGID1 was not accessed or modified.
- The operation depends on the existing database RLS policy for `brokerage_cases` to enforce admin-only updates. This must be verified against the current live policy catalog before production use; UI gating is not a substitute for RLS.
- The repository's tracked `supabase/migrations` directory does not contain the brokerage table definitions/policies, while the app reads and writes the brokerage tables. Reconcile migration history before any future schema work.

## Validation
- Added a static security-contract test for UUID validation, explicit admin/owner target verification, fail-closed lookup errors, and compare-and-set behavior.
- CI/typecheck/build results are pending the pull request workflow; do not treat this branch as released until all required checks pass.
- A real two-admin RLS end-to-end test remains outstanding.

## Remaining limitations
- Assignment is by UUID entry, not a directory of admin display names; this avoids exposing account directory data before its read policies are verified.
- No assignment history table/event was introduced because that would require a verified audit trigger or schema migration.
- No brokerage mandate create/update flow is added here; the mandate table is displayed read-only because its schema and write policies are not represented in tracked migrations.
