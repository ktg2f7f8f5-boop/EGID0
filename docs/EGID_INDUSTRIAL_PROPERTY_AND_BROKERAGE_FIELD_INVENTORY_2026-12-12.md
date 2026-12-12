# EGID Industrial Property & Brokerage — Field Inventory and Delivery Estimates
**Status:** Engineering inventory / implementation plan (not a verified database schema)
**Date:** 12 December 2026
**Branch:** `EGID-UNIFIED-FRAPPE-CORE`
**Scope:** EGID0 only; EGID1 remains untouched.

## 1. Audit method and confidence

This inventory was derived from:
- React `App.tsx` select/insert/update statements and visible workflow handlers.
- `data.ts` property type definitions and demo records.
- `DOMAIN_REQUIREMENTS.md` and `DOMAIN-ENTITIES.md`.
- Current Frappe `EGID Industrial Asset` DocType and API as a separate prototype.

**Initial schema limitation:** the tracked migration files in this repository do not contain the complete original definitions for every `industrial_properties` and brokerage table. A live Supabase catalog inspection was therefore performed on 12 December 2026 for the eight core tables, including columns, nullability, checks, foreign keys, RLS policies, triggers and row counts. The appendix below records those findings. This is a point-in-time engineering audit, not a production security certification.

Field status labels:
- **UI-used:** explicitly selected, inserted, or updated by current React code.
- **Required next:** needed to operate the full EGID brokerage process but not yet evidenced as implemented.
- **Verify schema:** column/policy/constraint must be confirmed against the actual Supabase catalog.

## 2. Industrial property master record

### 2.1 Current UI-used fields

| Field | Meaning | Current evidence / control |
|---|---|---|
| `id` | Stable record identifier | Supabase UUID selected |
| `reference_code` | EGID reference | Display and de-duplication key |
| `title_ar`, `title_en` | Bilingual property title | Draft form |
| `property_type` | Factory / warehouse / land / etc. | Draft form |
| `transaction_type` | Sale / lease / other supported | Draft form |
| `governorate`, `city`, `industrial_zone` | Administrative location | Draft form and filters |
| `address_text`, `google_maps_url` | Manual location and map link | Optional |
| `land_area_sqm`, `built_area_sqm` | Areas | Numeric inputs |
| `asking_price`, `currency` | Asking amount and currency | Numeric + currency |
| `description_ar`, `description_en` | Bilingual description | Draft form |
| `verification_status` | Verification state | Draft / pending / verified states in UI |
| `listing_status` | Publication state | Draft / active states in UI |
| `license_status`, `license_expiry_date` | License review metadata | UI and migration support |
| `created_by`, `created_at`, `updated_at` | Provenance and timestamps | Insert/select code |

### 2.2 Required next property fields

| Group | Fields to add or verify | Why it matters |
|---|---|---|
| Asset identity | asset subtype, plot/reference number, ownership entity, source/lead source | Avoid duplicate or untraceable offers |
| Land/building | frontage, depth, side lengths, floors, clear height, structural system, roof/shed type, loading access | Industrial suitability and comparison |
| Utilities | electricity capacity/voltage, water, sewer, gas, telecom, installed/available/not available/unknown per utility | Technical fit |
| Safety | Civil Defence status, fire system, inspection date, outstanding actions | Risk and readiness |
| Legal | title/ownership evidence status, land allocation contract, permitted activity, encumbrances, litigation declaration, authorized signatory | Brokerage authority and due diligence |
| Financial | asking price basis, tax inclusion, maintenance/service charges, installments, rent period/deposit, negotiability | Comparable commercial terms |
| Operations | current occupancy, operating status, shutdown/available date, equipment included/excluded | Actual deliverability |
| Verification | verifier, verification date, evidence references, expiry/recheck date, rejection reason | Controlled publication |
| Publication | approved_by, approved_at, published_at, pause reason, archive reason | Separation of verification and publication |
| Access | visit conditions, access contact via controlled records, PPE/safety requirements | Safe viewing operations |

Do not collect identity documents or sensitive legal evidence into ordinary public fields. Keep restricted document references in an access-controlled document vault with audit logging.

### 2.3 Property lifecycle target

`draft → submitted → completeness_check → verification_in_progress → verified / rejected → approved_for_publication → published → paused / archived`

Rules:
- `verified` is not equivalent to `published`.
- Publication requires a separate EGID authorization event.
- Any material change to ownership, price, area, license or legal status reopens the relevant verification checks.
- Unknown values must remain `unknown / not_verified / not_available`, never silently become zero or valid.
- Public projection excludes internal notes, owner contact details, restricted evidence and negotiation data.

## 3. Brokerage case / customer requirement

### Current UI-used fields

`id, property_id, client_user_id, assigned_to, request_type, requirements, status, created_at, updated_at`.

The current customer request stores a JSON requirements object containing the selected property's reference/title, budget minimum and maximum, currency, notes, and submitted language.

### Required next fields

- Case reference and case type: buyer requirement / seller mandate / lease / investment / valuation referral.
- Client organization and verified client contact preference.
- Industry/activity, intended use, required asset type and transaction.
- Location preferences: governorate, industrial zones, acceptable alternatives/radius.
- Area range, land/building area basis, height and technical requirements.
- Budget range, currency, total/per-sqm/monthly/annual basis, financing readiness.
- Target decision date, target possession/availability date, urgency and reason.
- Source channel, consent/provenance, assigned broker, supervisor, priority and SLA.
- Completeness score with explicit missing fields; no automated eligibility decision.
- Case close/lost reason and next-action date.

Validation: min ≤ max; explicit currency and value basis; no free-text-only requirement where structured values exist.

## 4. Brokerage workflow records

### 4.1 Mandates

Current UI-used columns:
`id, property_id, client_user_id, mandate_type, exclusivity, commission_basis, commission_value, start_date, end_date, status, created_at`.

Required next fields:
- Principal role (owner / authorized seller / buyer representative).
- Authority evidence reference, verification status, reviewer and approval time.
- Mandate scope, permitted marketing channels, price authority, negotiation authority.
- Commission payer, percentage/fixed basis, tax treatment, currency, trigger event.
- Exclusivity scope and dates, renewal/termination terms, conflict disclosure.
- Signed document reference, version, signature method and audit evidence.
- Expiry reminders and automatic stop-publication/review rule.

A draft mandate must not authorize public publication or negotiation.

### 4.2 Viewings

Current UI-used columns:
`id, case_id, scheduled_at, location_notes, status, created_by, created_at`.

Current UI statuses include `scheduled`, `completed`, `cancelled`, `no_show`.

Required next fields:
- Property ID, assigned staff/broker, organizer and approved attendee list.
- Access confirmation, visit instructions, safety/PPE acknowledgement.
- Actual start/end, attendance outcome, cancellation/no-show reason.
- Structured feedback: fit, objections, follow-up, next action.
- Evidence references and access log where applicable.

### 4.3 Offers and counteroffers

Current UI-used columns:
`id, case_id, amount, currency, terms_ar, terms_en, status, created_at`.

Current UI transitions include `submitted → countered / accepted / rejected` and `countered → accepted / rejected`.

Required next fields:
- Property ID, mandate ID, offeror role and authorized submitting actor.
- Offer version, parent/counteroffer ID, validity/expiry time.
- Price basis, deposit, payment schedule, taxes/fees, conditions precedent.
- Handover/possession date, included assets/equipment and exclusions.
- Reviewer, approval status, decision reason and immutable event history.
- Restricted document references; no direct public document URLs.

Acceptance must be conditional on valid authority and current mandate state.

### 4.4 Deals

Current UI-used columns:
`id, case_id, agreed_amount, currency, closed_at, agreement_reference, status, created_at`.

Current UI statuses include `pending → completed / cancelled / disputed`, and `disputed → completed / cancelled`.

Required next fields:
- Property, client, counterparty organization, accepted offer and mandate references.
- Deal type, agreed price basis, tax/fee breakdown and payment milestones.
- Contract version/reference, signing status/date, authorized signatories.
- Conditions precedent, handover date, actual completion date.
- Cancellation/dispute reason, responsible owner and resolution evidence.
- Commission calculation snapshot at deal creation; later mandate changes must not rewrite historical deal terms.

### 4.5 Commissions

Current UI-used columns:
`id, deal_id, commission_amount, currency, due_date, status, created_at`.

Current UI transitions include `pending → invoiced / paid / waived / disputed`, `invoiced → paid / waived / disputed`, and `disputed → paid / waived`.

Required next fields:
- Payable party, commission basis, rate/value, calculation base and calculation snapshot.
- Gross amount, tax, deductions, net amount, currency and rounding policy.
- Trigger/milestone, invoice reference/date, due date and overdue status.
- Collected amount/date, payment reference, receipt evidence and reconciliation.
- Waiver/dispute approver, reason, settlement status and audit events.

A UI status change is not proof of money received. Financial reconciliation must be separate and permissioned.

## 5. Cross-record integrity rules

1. A case can have multiple viewings and offer versions; one accepted offer may create at most one active deal unless an approved exception is recorded.
2. A deal must reference an accepted offer and a valid mandate where the transaction model requires one.
3. A commission must reference a completed/eligible deal and preserve the calculation basis used at creation.
4. No public listing without verified property + approved mandate/publication authorization.
5. No direct client-to-owner contact disclosure by default; controlled communications and explicit approval apply.
6. Every consequential transition records actor, timestamp, prior state, new state and reason.
7. Use server-side authorization and database constraints; frontend checks and compare-and-set updates are not sufficient alone.
8. Use idempotency keys for task creation, offer acceptance, deal creation, and financial record creation.
9. No sensitive documents or personal contact details in public projections.
10. A correction creates an auditable revision; do not silently overwrite material history.

## 6. Implementation gaps evidenced by current code

- Brokerage UI and workflow handlers exist in React and use Supabase directly.
- The tracked migration set does not contain the complete brokerage table definitions. Confirm the live catalog before relying on any inferred schema.
- Several transitions are guarded in the UI with status compare-and-set updates; database constraints/RPC enforcement and immutable history must be verified.
- The current property record form is materially smaller than the industrial technical/legal inventory in `DOMAIN_REQUIREMENTS.md`.
- The current Frappe `EGID Industrial Asset` DocType is a separate prototype and is not synchronized with the React/Supabase property records; follow the data ownership contract.
- Current UI does not prove that mandate evidence, counteroffer versioning, full deal conditions, or commission reconciliation are complete.

## 7. Delivery estimates

Planning estimates only. One person-day (PD) = approximately 6 focused engineering hours. Ranges include implementation and developer tests, but exclude external legal review, provider procurement, live data cleanup, and production hosting.

| Work package | Estimate (PD) | Primary output |
|---|---:|---|
| Live schema/RLS/trigger inventory and reconciliation | 2–4 | Verified schema + permission matrix |
| Property master field completion and validation | 4–7 | Complete industrial asset record |
| Verification/publication lifecycle and evidence controls | 3–5 | Separate approval gates and audit history |
| Brokerage case structured requirements | 2–4 | Guided buyer/seller requirement form |
| Mandate lifecycle and authority evidence | 3–5 | Draft, review, approval, expiry |
| Viewing workflow and feedback | 1.5–3 | Scheduling, outcome, follow-up |
| Offer/counteroffer versioning | 2.5–4 | Versioned commercial negotiation |
| Deal and contract milestone tracking | 2.5–4 | Accepted-offer-to-close workflow |
| Commission calculation and reconciliation | 2–4 | Snapshot, invoice, collection and dispute |
| Cross-record authorization/integrity tests | 3–5 | Negative/positive workflow suite |
| Arabic/English UI, print/export and mobile QA | 3–5 | Responsive bilingual release candidate |
| **Total** | **28.5–50 PD** | **Industrial property + brokerage stage** |

### Cost model

Do not treat the historical planning rate as a supplier quote. If a planning sensitivity is required, apply the previously used internal planning range of EGP 950–1,750 per engineering hour to 6-hour PDs:
- 28.5 PD: approximately EGP 162,450–299,250.
- 50 PD: approximately EGP 285,000–525,000.

These are scenario estimates, not a budget approval, vendor offer, or commitment. Re-estimate after the live schema/RLS audit and acceptance criteria are frozen.



## 9. Live Supabase catalog verification — 12 December 2026

Project `EGID0` (`pijmlbzwbwldsqdsgrsx`) reported `ACTIVE_HEALTHY` during this read-only inspection. No DDL, data update, migration application or policy change was performed.

### 9.1 Row counts at inspection

| Table | Rows |
|---|---:|
| `industrial_properties` | 3 |
| `property_owners` | 0 |
| `brokerage_cases` | 0 |
| `brokerage_mandates` | 0 |
| `brokerage_viewings` | 0 |
| `brokerage_offers` | 0 |
| `brokerage_deals` | 0 |
| `brokerage_commissions` | 0 |

Zero rows means the business workflows have not yet been exercised with persisted live test cases in these tables.

### 9.2 Confirmed schema and constraints

- `industrial_properties`: 25 columns including UUID, reference code, bilingual titles/descriptions, property/transaction type, governorate/city/zone, address, geography, land/building areas, asking price/currency, verification/publication states, creator/timestamps, license status/expiry and Google Maps URL. Unique reference code; positive land area; non-negative built area and asking price; enumerated status/type checks.
- `property_owners`: property ID, optional owner user/company IDs, ownership type, verification status and timestamp. A check requires at least one of owner user/company. Property FK cascades on property deletion.
- `brokerage_cases`: property ID, client user ID, assigned staff user ID, request type, JSONB requirements, status and timestamps. Status values are new, qualified, viewing, offer, negotiation, won, lost and cancelled.
- `brokerage_mandates`: property/client, mandate type, exclusivity, commission basis/value, start/end dates and status. Status values are draft, active, expired, terminated and completed.
- `brokerage_viewings`: case ID, scheduled timestamp, location notes, status, creator and timestamp. Status values are scheduled, completed, cancelled and no_show.
- `brokerage_offers`: case ID, submitter, amount/currency, Arabic/English terms and status. Status values are submitted, countered, accepted, rejected and withdrawn.
- `brokerage_deals`: case ID, agreed amount/currency, close timestamp, agreement reference and status. Unique constraint on case ID currently permits at most one deal per case.
- `brokerage_commissions`: deal ID, optional payer user, amount/currency, due date and status.

The full live catalog remains the authoritative reference for exact types and constraints; this summary intentionally omits unrelated platform tables.

### 9.3 Confirmed RLS policies

- All eight tables had RLS enabled.
- Public/anonymous access is not granted to the brokerage workflow tables.
- `industrial_properties` permits public SELECT only for active + verified listings; platform admins can manage records.
- `property_owners` and `brokerage_mandates` are platform-admin-only.
- `brokerage_cases` permits a client to create a new, unassigned case for themselves; clients can read their own cases; platform admins can update/delete.
- `brokerage_viewings` is admin-managed, with case-client scoped reads.
- `brokerage_offers` allows a client to submit an offer only for their own case and as `submitted`; reads are case-client scoped; admins can update.
- `brokerage_deals` permits case-client scoped reads and admin management.
- `brokerage_commissions` is platform-admin-only.

These policies are useful baseline controls, but the staff model is currently platform-admin centric rather than a full assigned-broker/supervisor resource scope. Do not infer that ordinary brokerage staff already have least-privilege row access.

### 9.4 Audit and workflow gaps confirmed

- Existing coarse audit triggers were present on industrial properties, brokerage cases and brokerage deals.
- No corresponding audit triggers were found on property owners, mandates, viewings, offers or commissions.
- The existing `private.write_audit_log()` records actor, operation, table and record ID, but not before/after snapshots or a structured review reason.
- Several lifecycle transitions are guarded by frontend status checks and compare-and-set updates. These do not replace server-side transition rules, separation of duties, or immutable event history.
- The UI allows a commission amount only when positive, but the current database check permits zero. Align database and UI validation before financial workflows are enabled.
- Brokerage tables have no real rows at inspection, so positive/negative row-scope behavior and full lifecycle E2E tests remain unproven.

### 9.5 Audit-history remediation prepared

A development migration has been added:
`supabase/migrations/20261212120000_brokerage_audit_event_history_v1.sql`

It creates a restricted audit-event table with before/after row snapshots and triggers across all eight property/brokerage tables. UPDATE/DELETE on audit events is rejected by a database trigger for ordinary application paths; this is append-only at the database application boundary, not cryptographic tamper-proof storage against a database owner/superuser. Actor identity is stored without an auth-user foreign key so account deletion cannot rewrite historical attribution. Static migration tests cover these controls. **The migration has not been applied to the connected Supabase project.** Before applying it, review retention, access, sensitive JSON fields, function ownership and restore strategy, then test on an isolated database.

A second development migration, `supabase/migrations/20261212123000_brokerage_status_and_amount_guards_v1.sql`, adds server-side allowed-transition guards for cases, mandates, viewings, offers, deals and commissions, and changes offer/deal/commission amounts from non-negative to strictly positive. The React deal form was aligned to reject zero. This migration is also committed only and has not been applied to the connected project.

### 9.6 Separate critical database security finding

The same Supabase catalog response reported `public.spatial_ref_sys` with RLS disabled. This remains a critical security finding and a production blocker. No remediation was applied. Do not enable RLS blindly: it can break required extension metadata reads, and any policy must be deliberately designed and tested with the extension owner. The connected project also previously reported PostGIS SECURITY DEFINER function exposure; re-run the current Security Advisor before any production release.

## 10. Acceptance gate

The stage is not complete until:
- Every required property and brokerage field has a defined type, validation, owner, visibility, and lifecycle rule.
- The live database schema, RLS, constraints, triggers and indexes are reconciled with this inventory.
- Buyer and seller/owner journeys pass end-to-end tests.
- Publication, mandate, offer, deal and commission transitions are enforced server-side.
- Cross-account and cross-role negative tests pass.
- Audit events, document access and bilingual exports are verified.
- No duplicate source-of-truth writes exist across Supabase and Frappe.

No merge to `main`, no change to EGID1, and no production activation is authorized by this planning document.


## 9.7 Technical/legal property editor — development implementation

The development branch now includes an additive first-pass field set in:
- `supabase/migrations/20261212140000_industrial_property_technical_legal_fields_v1.sql`
- `App.tsx` administrator property editor and its admin-only record projections.
- `tests/industrial-property-technical-fields.test.mjs`

Added fields:
- Plot identity: plot number and block number.
- Dimensions: plot length/width, building height and clear height.
- Structure: steel, reinforced concrete, mixed, other or unknown.
- Utilities: electrical capacity and connection status, water, drainage, natural gas and telecom status.
- Fire safety: recorded status and internal notes.
- Legal evidence tracking: ownership status/reference and building-permit status/reference.

All new fields are nullable where appropriate or default to `unknown`; unknown is not interpreted as absent, available, compliant or legally verified. Numeric measurements must be positive when supplied. The UI intentionally does not assume a rectangular plot area from length × width because parcel geometry may be irregular. Internal evidence references are excluded from the public property projection; this is not a document vault and does not authorize raw document URLs.

**Deployment state:** migration is committed to the development branch only and has not been applied to the live Supabase project. Until the migration is applied and schema cache refreshed in a controlled staging environment, the new editor fields cannot be considered live/persisted. The live database, RLS, audit behavior and real property records have not been altered by this change.


## 9.8 Structured brokerage intake — development implementation

The client brokerage request form now captures structured qualification attributes in the existing `brokerage_cases.requirements` JSON document, without adding parallel database columns:
- industrial activity and preferred city / industrial zone;
- minimum and maximum required area in square metres;
- required electrical capacity in kVA;
- license acceptance criteria;
- target acquisition / occupancy timeline;
- existing budget range and free-text notes.

The form validates numeric ranges and rejects inverted minimum/maximum values. Missing values remain null/unspecified. The request remains `new` on submission and is not an offer, mandate, or contractual commitment. The client-facing intake does not accept property images or legal documents.

The change is compatible with the existing case table shape and is committed to the development branch. It does not create a broker assignment, seller mandate, viewing, offer, deal or commission automatically. Those records require explicit internal workflow actions and their own authorization checks.

The administrator brokerage queue also displays these qualification attributes alongside each case, so staff can triage using the submitted structured facts rather than opening only the free-text notes. Visibility remains subject to the existing admin queue access rules.
