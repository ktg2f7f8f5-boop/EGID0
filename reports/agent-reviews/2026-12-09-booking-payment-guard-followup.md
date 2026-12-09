# EGID0 — Booking Payment Guard Follow-up Review

- Date: 2026-12-09 (UTC)
- Repository: `ktg2f7f8f5-boop/EGID0`
- Branch: `audit/initial-baseline`
- Reviewed live project: `pijmlbzwbwldsqdsgrsx` (read-only)
- Final implementation commit: `e36764e72c98663a006e6c967b15bcf383b0a4ed`

## Additional issue found

The first staged booking guard verified a matching payment when a booking transitioned to `confirmed`, and locked that payment row `FOR SHARE` during the confirmation transaction. Reviewing the live `payments` and `bookings` columns and policies exposed a lifecycle gap: without companion protection, a later admin update could downgrade the verified payment or detach it from the already-confirmed booking. A delete path could also remove the evidence row if a privileged database path allowed deletion.

## Changes staged in the migration

Updated `supabase/migrations/20261209221000_egid0_booking_confirmation_verified_payment_guard_v1.sql` to add:

1. A booking-side trigger requiring `bookings.payment_status = 'verified'` and a matching `payments.status = 'verified'` row before confirmation. The payment row is locked `FOR SHARE` to serialize confirmation against concurrent payment changes.
2. A payment update trigger that prevents changing status away from `verified` or changing `booking_id` when the old booking is still `confirmed`.
3. A payment delete trigger that prevents deleting a verified payment while its booking remains `confirmed`.
4. All trigger functions are `SECURITY INVOKER`, schema-qualify table references, and pin `search_path` to `pg_catalog`. Direct EXECUTE is revoked from PUBLIC, anon, and authenticated; trigger execution is attached to the trigger objects.

Added contract tests in `tests/security-contracts.test.mjs` for the payment update/detach and delete guards.

## Evidence checked (read-only)

- Live `bookings` includes `payment_status` and `booking_status`.
- Live `payments` includes `booking_id` and `status`.
- Live RLS policies include admin update policies for both tables.
- Existing audit triggers are present on both tables.
- No test booking/payment rows were created or modified.

## Validation status

- Static contract assertions were added, but were not executed locally.
- No GitHub Actions run was returned for final commit `e36764e72c98663a006e6c967b15bcf383b0a4ed`; CI status is unverified.
- No isolated PostgreSQL/Supabase replay environment was available, so SQL runtime behavior and concurrency tests remain unverified.
- No production migration was applied. This migration remains staged for isolated validation and owner approval only.

## Important concurrency note

The row lock on the verified payment during booking confirmation is intended to serialize confirmation with a concurrent payment status/association update. The payment-side trigger checks the committed booking state after acquiring its payment-row update lock. A real two-session concurrency test is still required in an isolated database before relying on this behavior.

## Scope confirmation

- EGID1 untouched; `main` untouched.
- No production Supabase schema, policy, storage, user, role, secret, or data mutation.
- No secrets or real customer data added.
