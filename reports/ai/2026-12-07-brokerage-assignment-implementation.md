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
- Read-only inspection of the live policy catalog confirmed `brokerage_cases_admin_update` applies to `authenticated` and requires `private.is_platform_admin()` in both `USING` and `WITH CHECK`. `user_roles_admin_only` and `platform_ownership_admin_only` are likewise restricted to `private.is_platform_admin()`. UI gating is therefore backed by the currently observed RLS policy, not relied on alone.
- Read-only schema inspection confirmed `brokerage_cases.assigned_to` is nullable UUID with a foreign key to `auth.users(id)`, and RLS is enabled on `brokerage_cases`, `user_roles`, and `platform_ownership`.
- The live project reports 24 applied migrations, while the tracked `supabase/migrations` directory currently contains only 7 SQL files and does not contain the core brokerage schema/policy migrations. Reconcile the complete migration history before any future schema work.

## Validation
- Added a static security-contract test for UUID validation, explicit admin/owner target verification, fail-closed lookup errors, and compare-and-set behavior.
- CI/typecheck/build results are pending the pull request workflow; do not treat this branch as released until all required checks pass.
- The live schema currently reports zero rows in `brokerage_cases`, `user_roles`, and `platform_ownership`; there is no real admin identity or case to use for an authenticated end-to-end assignment test. A real two-admin RLS end-to-end test remains outstanding.
- The current Supabase Security Advisor output still reports a critical RLS-disabled `public.spatial_ref_sys` table. This remains a separate production security blocker and was not modified.

## Remaining limitations
- Assignment is by UUID entry, not a directory of admin display names; this avoids exposing account directory data before its read policies are verified.
- No assignment history table/event was introduced because that would require a verified audit trigger or schema migration.
- No brokerage mandate create/update flow is added here; the mandate table is displayed read-only because its schema and write policies are not represented in tracked migrations.
