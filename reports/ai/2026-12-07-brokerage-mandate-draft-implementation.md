# Brokerage mandate draft workflow — implementation note

Date: 2026-12-07
Repository: `ktg2f7f8f5-boop/EGID0`
Base: `main`
Branch: `feature/brokerage-mandate-drafts-20261207`

## Verified live contract (read-only)
- `brokerage_mandates` has: `property_id`, `client_user_id`, `mandate_type`, `exclusivity`, `commission_basis`, nullable `commission_value`, nullable `start_date` / `end_date`, and `status`.
- Database checks accept mandate types `sale|lease|purchase|rental`, exclusivity `exclusive|non_exclusive`, commission basis `fixed|percentage|separate_agreement`, and statuses `draft|active|expired|terminated|completed`. Commission value cannot be negative.
- The live policy `brokerage_mandates_admin_only` grants authenticated access only when `private.is_platform_admin()` is true for both USING and WITH CHECK.
- The profile read policy permits platform admins to read profiles; the user-role policy is admin-only.
- The live table currently has zero mandate rows. The inventory currently has three property rows.

## Implemented
- Admin-only form creates draft mandates only, using an existing verified property.
- Client UUID is validated and the target must have an active profile plus an explicit `client` role.
- Mandate type and exclusivity map directly to database check constraints.
- Commission supports `separate_agreement` and `percentage`. Percentage is constrained to (0, 100]. Fixed-amount commission is deliberately omitted from the UI because the existing table has no currency field for that amount.
- Start/end date ordering is validated.
- New records are always inserted with `status='draft'`. No UI action activates a mandate.
- The interface states that ownership evidence, authority, signatures and management approval must be reviewed before activation/publication.

## Safety
- No DDL, migration, live write, role grant, user creation, seed data, secret, or dependency change.
- EGID1 untouched.
- The workflow depends on the verified admin-only RLS policy.
- A real authenticated end-to-end test is not possible yet because the live project has zero Auth users and zero user-role rows. The code and test suite can verify the guards, but not a real client account's journey.

## Validation
- Added a static contract test for admin gating, active-client and client-role verification, verified-property requirement, percentage and date validation, and draft-only status.
- CI/typecheck/build results are pending this pull request's checks.
- The broader live migration-history reconciliation remains outstanding: the database reports 24 applied migrations, while the tracked migration directory contains only a subset.
