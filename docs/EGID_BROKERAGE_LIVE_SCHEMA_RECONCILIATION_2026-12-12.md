# EGID Brokerage — Live Schema Reconciliation

**Inspection date:** 2026-12-12  
**Repository:** `ktg2f7f8f5-boop/EGID0`  
**Working branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Branch head at inspection:** `51636e643688dec812f9bec0e0e763b5ddd9f3ac`

## Scope and safety

- The EGID0 Supabase project was inspected using read-only project, migration, table, column, policy and trigger queries.
- No SQL migration was applied, no row was inserted or updated, and no production setting was changed.
- EGID1 was not queried or modified.
- This document records the live database state separately from branch-only SQL files. A migration present in Git is not evidence that it has been applied to Supabase.

## Live migration boundary

The connected EGID0 database migration history currently ends at:

`20261209162046 add_google_maps_links`

The following development-branch migrations are **not present** in the live migration history and must not be treated as active database controls:

- `20261212120000_brokerage_audit_event_history_v1.sql`
- `20261212123000_brokerage_status_and_amount_guards_v1.sql`
- `20261212140000_industrial_property_technical_legal_fields_v1.sql`
- `20261212150000_brokerage_role_assignment_scope_v1.sql`

Do not apply these files to the connected project as part of this continuation. First reconcile them against a disposable staging database, run the full migration and RLS suite, and obtain the required deployment approval.

## Live brokerage table shape

The current live tables contain these columns:

| Table | Live columns |
|---|---|
| `brokerage_cases` | `id, property_id, client_user_id, assigned_to, request_type, requirements, status, created_at, updated_at` |
| `brokerage_mandates` | `id, property_id, client_user_id, mandate_type, exclusivity, commission_basis, commission_value, start_date, end_date, status, created_at` |
| `brokerage_viewings` | `id, case_id, scheduled_at, location_notes, status, created_by, created_at` |
| `brokerage_offers` | `id, case_id, submitted_by, amount, currency, terms_ar, terms_en, status, created_at` |
| `brokerage_deals` | `id, case_id, agreed_amount, currency, closed_at, agreement_reference, status, created_at` |
| `brokerage_commissions` | `id, deal_id, payer_user_id, commission_amount, currency, due_date, status, created_at` |

### Consequential data-model gaps

1. Offers have no parent/counteroffer link or version number. The current UI changes an offer's status to `countered`; it does not create a separately versioned counteroffer with a new amount and terms.
2. Deals reference a case but do not reference the accepted offer or the mandate that authorized the transaction.
3. Commission rows do not preserve the commission basis, rate/value, calculation base, rounding/tax policy, or a calculation snapshot.
4. The UI currently asks an administrator to enter the commission amount manually. Do not invent an automatic rate or silently derive a commission from an unlinked mandate.
5. The live mandate schema supports `fixed`, `percentage`, and `separate_agreement` commission bases. The current mandate form only offers percentage and separate agreement; fixed-basis capture is still missing.
6. Mandates do not yet contain the full authority evidence, signer, approval, permitted negotiation/publication scope, payer, tax treatment, and expiry-control fields required by the field inventory.

These are implementation gaps, not reasons to relax existing controls.

## Live RLS and audit boundary

The read-only policy inspection showed:

- Brokerage cases: client-scoped create/read; platform-admin update/delete.
- Brokerage mandates: platform-admin only.
- Brokerage viewings: platform-admin writes; case-client scoped reads.
- Brokerage offers: a client may submit an offer for their own case; platform-admin review/update; case-client scoped reads.
- Brokerage deals: platform-admin writes; case-client scoped reads.
- Brokerage commissions: platform-admin only.
- The new brokerage agent/supervisor scoped-read policies in the development migration are not active in the live database.

The live database currently has the older `private.write_audit_log()` triggers on industrial properties, brokerage cases and brokerage deals. The new `brokerage_audit_events` table and the broader append-only brokerage audit triggers are not active in the live database. The assignment-event history table from the development migration is also not active.

## Current implementation interpretation

- React currently performs several brokerage operations through direct Supabase table calls. RLS is the live authorization boundary; frontend checks and compare-and-set updates are additional safeguards, not substitutes for server authorization.
- The branch now has PostgreSQL/PGlite integration tests for the new status/amount guards and append-only audit migration. Those tests validate the migration SQL in an isolated test database; they do not prove the migrations are active in the connected Supabase project.
- The branch also has a mocked Frappe adapter journey test. It is not a live Frappe transaction and does not change the current Supabase system-of-record.
- The current branch must not claim a complete live brokerage journey until staging tests prove the real database authorization and persistence behavior.

## Required next implementation sequence

1. Reconcile the four branch-only migrations against a disposable staging schema and add migration-order, rollback and RLS tests.
2. Add field-limited server-side workflow actions for asset review/publication, case qualification, viewing, offer submission and versioned counteroffers.
3. Make deal creation reference the accepted offer and the exact mandate used; enforce one active deal per accepted offer and idempotent creation.
4. Snapshot the mandate's commission basis and terms into the deal/commission record. Support fixed, percentage and separate-agreement terms without guessing; preserve the calculation base, currency, rounding, tax and payer decisions.
5. Add commission invoicing, collection evidence, reconciliation and waiver/dispute approval as separate permissioned actions. A status change alone must never imply money was received.
6. Replace direct UI writes with the approved server-side workflow actions, then run cross-account RLS tests and browser UAT on a real staging environment.
7. Keep `main` and `EGID1` untouched until all release gates and explicit approval are satisfied.

## Deferred PostGIS advisory

The live database advisor reports that `public.spatial_ref_sys` has RLS disabled. This is a critical database security advisory. It was not changed in this inspection. Because GIS/PostGIS work is deferred, do not apply a blanket RLS change without first defining the required read policy; close this advisory before enabling GIS/PostGIS production workflows.


## Commission receipt ledger — branch-only addition (2026-12-12)

A new migration, `20261212160000_brokerage_commission_payment_ledger_v1.sql`, adds an append-only payment-event ledger and a finance/platform-admin-only recording function.

- Each receipt requires a positive amount, matching currency, payment reference, evidence reference, receipt timestamp and authenticated recording actor.
- Partial receipts are supported and remain visible as separate immutable events.
- The database function locks the commission row, rejects overpayment and marks the commission `paid` only when the accumulated evidenced receipts exactly equal the commission amount.
- Direct anonymous/authenticated table writes are revoked; finance/platform admins receive read access through RLS, while the SECURITY DEFINER function is the controlled write path.
- The integration test covers partial settlement, exact settlement, unauthorized actor, mismatched currency, malformed evidence, overpayment, append-only behavior and anonymous denial.

**Release boundary:** this migration and its RPC are branch-only. The existing React commission controls have not yet been switched to the new RPC, and the live Supabase database has not been changed. Do not treat the new ledger as operational until staging migration, RPC tests, frontend integration and cross-role RLS tests pass.
