# EGID Phase 1 — Field-by-field property & brokerage inventory, estimates and release gates
**Date:** 12 December 2026  
**Branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Status:** Product inventory / migration design. Not a production-data migration authorization.

## Executive decision
Phase 1 is restricted to (A) industrial property master data and its verification/publication lifecycle, and (B) the brokerage lifecycle from client request through mandate, assignment, viewing, offer, deal and commission. The current React implementation is still Supabase-first. Frappe is not yet a complete replacement. No merge to `main`, no changes to `EGID1`, and no customer-data cutover are permitted before the release gates below and explicit owner approval.

## Evidence classification
- **UI-confirmed:** fields selected, entered or written by the current React application.
- **Migration-confirmed:** constraints present in tracked SQL migration files.
- **Previously live-schema inspected:** facts documented in the dated brokerage readiness/implementation reports. These are useful evidence, but the underlying full DDL and complete live policy export must still be reconciled into the repository.
- **Proposed:** target fields or controls required for a safe Frappe implementation, not claimed to exist today.

The tracked Supabase migration folder is incomplete relative to the previously observed live migration history. Do not treat this document as a full reproducible schema dump.

## A. Industrial property — field inventory

| Field / group | Current source field | Evidence / expected type | Frappe target | Gap / validation |
|---|---|---|---|---|
| Stable reference | `id`, `reference_code` | UI reads UUID id and optional reference code | `source_system`, `source_record_id`, `reference_code` | Proposed idempotency crosswalk; preserve original UUID |
| Arabic title | `title_ar` | UI required text | `title_ar` | Added to Frappe DocType and live submission form; optional on the API while `asset_title` remains the compatibility-required title. |
| English title | `title_en` | UI optional text | `title_en` | Added to Frappe DocType and live submission form; remains independent from Arabic title. |
| Property type | `property_type` | UI enum; observed values include factory, warehouse, land and related categories | `asset_type` + explicit mapping | Current Frappe enum differs; publish approved mapping table |
| Transaction type | `transaction_type` | UI enum sale/lease | `transaction_type` | Map sale/lease plus purchase/rental if source supports them |
| Governorate | `governorate` | UI text, nullable | `governorate` | Present in Frappe; normalize via controlled dictionary later |
| City | `city` | UI text, nullable | `city` | Present; determine requiredness before migration |
| Industrial zone | `industrial_zone` | UI text, nullable | `industrial_zone` | Present |
| Manual address | `address_text` | UI text, nullable | `location_address` | Existing Frappe name differs; map |
| Google Maps URL | `google_maps_url` | Migration-confirmed nullable HTTPS URL, max 2048; Google Maps host/path allow-list | `google_maps_url` | Frappe validator currently uses its own allow-list; align both validators and tests |
| Land area | `land_area_sqm` | UI numeric nullable; positive when supplied | `land_area_sqm` | Added as a separate Frappe field and live form input; positive when supplied. |
| Built area | `built_area_sqm` | UI numeric nullable; non-negative when supplied | `built_area_sqm` | Added as a separate Frappe field and live form input; never merged with land area. |
| Asking price | `asking_price` | UI numeric nullable; non-negative | `asking_price` | Added to Frappe DocType and live form as a numeric field; non-negative server validation. |
| Currency | `currency` | UI default EGP | `currency` | Added with controlled EGP/USD/EUR options; expand only after source currency reconciliation. |
| Arabic description | `description_ar` | UI optional text | `description_ar` | Added to Frappe DocType and live submission form; separate from legacy `description`. |
| English description | `description_en` | UI optional text | `description_en` | Added to Frappe DocType and live submission form; separate from Arabic description. |
| Verification state | `verification_status` | UI values include pending/verified; Frappe workflow Draft/Pending Review/Verified/Rejected | `verification_status` | Explicit mapping and server-only transitions |
| Listing state | `listing_status` | UI draft/active; current Frappe Unpublished/Published/Paused/Archived | `publication_status` | Explicit mapping; only verified can publish |
| Licence state | `license_status` | Migration-confirmed enum: valid, renewed, renewal_required, expired, unavailable, under_review | `license_status` | Added to Frappe. New client submissions are forced to `under_review`; only authorized human review can change the state. |
| Licence expiry | `license_expiry_date` | Nullable date, migration-confirmed | `license_expiry_date` | Added to Frappe and submission/review forms. Unverified dates are masked from the public catalogue until status is `valid` or `renewed`. |
| Record owner | `created_by` | UI writes current session UUID | `submitted_by` + owner link | Identity crosswalk required |
| Created/updated | `created_at`, `updated_at` | UI selects; timestamp semantics | Frappe creation/modified + source timestamps | Preserve original source timestamps in migration metadata |
| Internal notes | not in public property select | Admin-only operational data | `internal_notes` | Existing Frappe permlevel 1; test no public leakage |
| Evidence documents/photos | not fully enumerated in inspected UI slice | Not fully verified | child DocType / private File links | Separate inventory and private-file migration plan required |

### Property workflow invariants
1. Public catalogue returns only verified and active/published properties.
2. Submitter cannot self-verify or self-publish.
3. Verification and publication state changes are server workflow actions, never direct client writes.
4. Public responses exclude owner identifiers, internal notes, reviewer notes and private documents.
5. Invalid area, price, currency, licence enum or Maps URL is rejected server-side.
6. Arabic and English fields are preserved independently.
7. Land area and built area remain separate values.

## B. Brokerage — field inventory

### B1. Brokerage case / client request

| Field | Current source | Evidence / rule | Frappe target / decision |
|---|---|---|---|
| Case ID | `id` | UUID primary identifier in UI | Frappe name + source UUID crosswalk |
| Linked property | `property_id` | Nullable; can be general request or property-linked | Link to EGID Industrial Asset; preserve null for general mandate requests |
| Client | `client_user_id` | Authenticated client owns case | Link to EGID Organization Member / User after identity model is finalized |
| Assigned officer | `assigned_to` | Nullable UUID; admin assignment; validated active admin/owner | Link User; assignment action audited |
| Request type | `request_type` | UI examples buy; source enum values require full live DDL confirmation | Select with approved mapping |
| Requirements payload | `requirements` JSON | UI writes property reference/title snapshots, budget_min, budget_max, currency EGP, notes, submitted_language | Structured fields + child details; retain original JSON in migration audit for lossless conversion |
| Status | `status` | Observed DB states: new, qualified, viewing, offer, negotiation, won, lost, cancelled | Frappe workflow with explicit transition graph |
| Created / updated | `created_at`, `updated_at` | UI timestamps | Frappe timestamps + preserved source timestamps |
| Audit | trigger-backed `audit_logs` | Existing report documents brokerage case audit trigger | Frappe immutable event log; actor/action/before-after/time |

### B2. Brokerage mandate

| Field | Current source | Verified contract from dated report | Frappe target / decision |
|---|---|---|---|
| Mandate ID | `id` | UUID | Source crosswalk |
| Property | `property_id` | Required verified property | Link to Industrial Asset |
| Client | `client_user_id` | Required active profile + explicit client role | Link to Organization Member / User |
| Type | `mandate_type` | sale, lease, purchase, rental | Select; preserve exact values |
| Exclusivity | `exclusivity` | exclusive / non_exclusive | Select |
| Commission basis | `commission_basis` | fixed / percentage / separate_agreement in DB; current UI only offers percentage/separate_agreement | Support all DB values; fixed requires amount + currency fields |
| Commission value | `commission_value` | Nullable, non-negative; percentage UI validates >0 and <=100 | Decimal plus basis-specific validation |
| Start date | `start_date` | Nullable | Date |
| End date | `end_date` | Nullable; cannot precede start | Date + server validation |
| Status | `status` | draft, active, expired, terminated, completed; UI creates draft only | Workflow; activation requires document and authority checks |
| Documents / authority | not represented in current mandate UI | Ownership evidence, authorization, signatures and management approval are pre-activation requirements | Child table/private file references + review status; design required |

### B3. Viewing

| Field | Current source | Evidence / rule | Frappe target |
|---|---|---|---|
| Viewing ID | `id` | UUID | Source crosswalk |
| Brokerage case | `case_id` | Required link | Link to Brokerage Case |
| Schedule | `scheduled_at` | UI requires future datetime on creation | Datetime; timezone policy required |
| Location notes | `location_notes` | Optional text, UI max 500 | Small Text |
| Status | `status` | scheduled → completed / cancelled / no_show | Workflow transition action |
| Creator | `created_by` | Current authenticated admin set server-side (per readiness report) | Link User, server assigned |
| Created at | `created_at` | timestamp | Frappe timestamp + source metadata |

### B4. Offer

| Field | Current source | Evidence / rule | Frappe target |
|---|---|---|---|
| Offer ID | `id` | UUID | Source crosswalk |
| Brokerage case | `case_id` | Required | Link to case |
| Amount | `amount` | Numeric | Currency precision + >0 validation to confirm against DB constraints |
| Currency | `currency` | EGP/USD/EUR exposed in UI for deal; offer currency from source | Currency |
| Arabic terms | `terms_ar` | Optional text | Text Editor |
| English terms | `terms_en` | Optional text | Text Editor |
| Status | `status` | submitted / countered / accepted / rejected as implemented | Workflow; only client submits, admin decides |
| Created at | `created_at` | timestamp | Frappe timestamp |

### B5. Deal

| Field | Current source | Evidence / rule | Frappe target |
|---|---|---|---|
| Deal ID | `id` | UUID | Source crosswalk |
| Case | `case_id` | Unique one deal per case per dated report | Link + unique constraint |
| Agreed amount | `agreed_amount` | Required by UI | Currency amount; >0 validation |
| Currency | `currency` | UI choices EGP/USD/EUR | Currency |
| Closed at | `closed_at` | Set when completed | Datetime; server assigned |
| Agreement reference | `agreement_reference` | Optional text max 120 in UI | Data |
| Status | `status` | pending / completed / cancelled / disputed | Workflow |
| Created at | `created_at` | timestamp | Frappe timestamp |

### B6. Commission

| Field | Current source | Evidence / rule | Frappe target |
|---|---|---|---|
| Commission ID | `id` | UUID | Source crosswalk |
| Deal | `deal_id` | Required | Link to Deal |
| Commission amount | `commission_amount` | Required positive UI value | Currency amount; no automatic rate assumption |
| Currency | `currency` | EGP/USD/EUR UI | Currency |
| Due date | `due_date` | Nullable date | Date |
| Status | `status` | pending / invoiced / paid / waived / disputed | Workflow |
| Created at | `created_at` | timestamp | Frappe timestamp |

## C. Confirmed rules vs unresolved schema questions

**Confirmed from current source/UI and dated database inspection:**
- Property field names and client/admin flows listed above are used by React.
- Brokerage UI directly queries and mutates six tables: cases, mandates, viewings, offers, deals and commissions.
- Case status list and role/RLS behavior are recorded in the 2026-12-07 readiness report.
- Mandate enums and admin-only RLS are recorded in the 2026-12-07 mandate report.
- Property licence enum and Maps URL restrictions exist in tracked SQL migrations.
- UI creates a brokerage mandate as draft only; it does not activate it.
- Client creates a case for self; admin controls assignment, qualification, viewing, offer review, deal and commission actions.

**Must be obtained before final migration DDL or any data conversion:**
- Complete CREATE TABLE/ALTER TABLE history for all seven entities and their related indexes, FKs, triggers and functions.
- Full deployed RLS policies and grants, not only policy summaries.
- Exact allowed request_type and offer status check constraints.
- All nested keys in `requirements`, including any older client payload versions.
- Document/file linkage and retention policy.
- Identity/organization ownership model and source-to-Frappe user crosswalk.
- Currency precision and financial rounding rules.
- Whether commission amount is fixed in currency or calculated from mandate basis, and who authorizes it.

## D. Frappe schema gap register

| Frappe component | Current state | Required Phase 1 action |
|---|---|---|
| EGID Industrial Asset | Exists; bilingual and commercial/licence fields now added | Remaining: technical/utility/structure fields, source UUID, owner/org link, private evidence-document model and source identity crosswalk |
| EGID Asset Inquiry | Exists, subject, asset, contact, message, status, requester, assignee | Verify owner-scoped read; inquiry is not a brokerage case and must remain a separate request type |
| EGID Brokerage Case | Not present in current branch tree | Create DocType, ownership, assignment, workflow, audit |
| EGID Brokerage Mandate | Not present | Create DocType, draft-only create, evidence checklist, activation approval |
| EGID Brokerage Viewing | Not present | Create DocType, schedule and outcome workflow |
| EGID Brokerage Offer | Not present | Create DocType, client submit/admin review, bilingual terms |
| EGID Brokerage Deal | Not present | Create DocType, unique case link, accepted-offer origin, completion/dispute |
| EGID Brokerage Commission | Not present | Create DocType, amount/currency/due date, invoice/payment/dispute states |
| EGID Audit Event | Not yet verified in current branch | Immutable server-side event record for all sensitive transitions |

## E. Estimates by unit

These are **planning estimates in person-days**, not committed delivery dates. They assume one Frappe/Python engineer, one React/TypeScript engineer, part-time QA/security support, and a working staging environment. Work can overlap only where dependencies allow.

| Unit | Scope | Effort (person-days) | Elapsed estimate |
|---|---|---:|---:|
| Property schema and migration crosswalk | Complete property fields, validation, owner/org, bilingual, source ID | 5–8 | 1–2 weeks |
| Property API and publication workflow | Create/read/update, verify/publish/pause, public-only list, permission tests | 5–8 | 1–2 weeks |
| Property UI adapter | Replace direct Supabase property reads/writes with Frappe adapter; bilingual mapping | 4–6 | 1 week |
| Brokerage case | DocType, client ownership, admin assignment, status graph, audit | 5–8 | 1–2 weeks |
| Brokerage mandate | Draft, client/property validation, documents/authority gate, activation workflow | 4–7 | 1–2 weeks |
| Viewings | Scheduling, outcome, access and case linkage | 2–4 | 0.5–1 week |
| Offers | Client submission, counter/accept/reject, concurrency and audit | 3–5 | 1 week |
| Deals | Accepted offer conversion, unique case constraint, lifecycle | 3–5 | 1 week |
| Commissions | Fixed/percentage/agreement basis, currency, due date and status | 3–5 | 1 week |
| Brokerage UI adapter | Replace all six direct Supabase flows; preserve Arabic/English and admin/client screens | 6–9 | 1–2 weeks |
| Integrated QA/security/UAT | Owner isolation, RBAC, workflow transitions, race tests, data reconciliation, regression | 6–10 | 1–2 weeks |
| **Phase 1 total** | Property + brokerage end-to-end | **46–75** | **6–10 weeks** |

Elapsed time is not the sum of each row because engineering streams can overlap. If the full Supabase DDL/RLS history is missing, add **4–7 person-days** to recover and reconcile it before writing migration scripts. Staging setup/availability is a prerequisite and may extend calendar duration.

### Budget basis
Use a provisional blended engineering rate assumption of **EGP 950–1,750/hour**, and 8 hours per person-day. For 46–75 person-days, the Phase 1 labor envelope is approximately **EGP 350,000–1,050,000** before contingency. This is a planning range only, not a vendor quotation. Keep a 15% contingency separately controlled by the owner. Hosting, MariaDB, backups, private file storage/egress, domain, email and monitoring are excluded until the deployment design and provider quotations are selected. Before contracting, obtain at least two written quotes against this scope and acceptance matrix.

## F. Phase 1 acceptance gates (no merge before all pass)

1. Source schema and RLS policy snapshot reconciled with repository migrations.
2. Property fields mapped losslessly; test import/export round-trip on synthetic data.
3. Property owner isolation, reviewer permissions, verified-only public publication, internal-data exclusion.
4. Brokerage case ownership, admin assignment, status transitions and audit trail.
5. Mandate draft and activation evidence gate, client identity validation and no self-approval.
6. Viewing schedule and outcome workflow, including invalid/past date rejection.
7. Offer transitions and race-condition tests; accepted offer is the only route to deal creation.
8. Deal uniqueness and amount/currency validation.
9. Commission basis and approval controls; no guessed commission calculation.
10. React UI uses Frappe for migrated vertical slices; no hidden Supabase fallback when live mode is configured.
11. Arabic/English, RTL/LTR, mobile and accessibility smoke tests.
12. Automated tests, security review, staging UAT, backup/restore rehearsal and signed owner acceptance.
13. Branch CI and Pages deployment successful; deployed artifact SHA matches tested branch commit.
14. Only after the above, prepare a separate merge proposal. No automatic merge.

## G. Work order
1. Recover and reconcile the full live schema/RLS/migration history.
2. Finish the property field crosswalk and add missing Frappe fields/tests.
3. Complete the property vertical slice end-to-end.
4. Implement brokerage DocTypes and server workflows in dependency order: case → mandate → viewing → offer → deal → commission.
5. Replace React Supabase calls for property and brokerage only after matching Frappe endpoints and tests exist.
6. Run synthetic end-to-end scenarios with distinct client, broker, reviewer and approver accounts.
7. Prepare Phase 1 release report and merge recommendation; await owner approval.

## H. AI assistants and agents — architecture reservation, not Phase 1 blocker
Keep an extension point for the EGID contextual assistant and future specialist agents. During Phase 1, establish safe read-only knowledge retrieval from published platform content, permission-filtered context, audit logs, and a server-side provider abstraction. Do not allow agents to approve property publication, issue official replies, change financial records, or contact customers autonomously. Specialist agents (property, brokerage, licensing, finance, operations) follow after core roles, records, APIs and audit are stable.


## Phase 1 implementation update — bilingual and commercial property fields

The Frappe Industrial Asset DocType now includes separate Arabic/English titles and descriptions, separate land and built areas, asking price with controlled EGP/USD/EUR currency, and industrial licence review status/expiry. The authenticated submission API accepts and validates these fields; the public verified/published projection includes the bilingual/commercial/licence fields while continuing to exclude internal notes and reviewer evidence. Licence state remains an administrative evidence status, not a legal certification.

**Still open:** technical utilities/structure fields, evidence document model, owner/organization identity crosswalk, and complete source-schema reconciliation. No Supabase migration was applied and no customer data was converted.


## Verified Frappe property-field implementation — 12 December 2026

The following Phase 1 subset is implemented on `EGID-UNIFIED-FRAPPE-CORE`:

- Separate Arabic/English title and description fields.
- Separate land and built area values.
- Asking price and controlled EGP/USD/EUR currency.
- Industrial licence status and expiry date.
- API and DocType validation for numeric commercial fields and controlled currency/licence values.
- Live property submission form and Frappe adapter mappings.
- Human-only licence review action exposed in the EGID operations panel.

**Licence governance:** the public submission API does not accept a licence-status decision. It always stores `under_review`. Only System Manager or EGID Verification Officer may use `review_asset_license`; the DocType blocks direct edits to licence workflow fields outside the guarded server action. Submitted expiry dates are not publicly exposed until the status is `valid` or `renewed`.

**Release evidence:** static checks and preview deployment passed for commit `a4a449e8e525d651154ff20f5b6c6940ffbae102` (workflow runs 48965390574 and 48965384038). The checks include 80 Agent Runtime tests, 10 isolated Frappe assistant endpoint behavior tests, 171 Node/UI tests, Python compilation, DocType JSON validation, frontend syntax checks including the unified assistant hub, and the Vite build.

**Still not exercised:** live Frappe deployment, live Supabase/PostgreSQL, production API secrets, and real OpenAI/Gemini requests. The preview remains static GitHub Pages.
