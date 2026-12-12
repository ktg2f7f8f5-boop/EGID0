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

**Important schema limitation:** the tracked Supabase migrations in this repository do not define the complete `industrial_properties` or brokerage table schemas used by the React app. The UI code proves which columns it currently requests or writes; it does not prove all database constraints, indexes, RLS policies, triggers, or hidden columns. Those require a live schema export and policy review before production.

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

## 8. Acceptance gate

The stage is not complete until:
- Every required property and brokerage field has a defined type, validation, owner, visibility, and lifecycle rule.
- The live database schema, RLS, constraints, triggers and indexes are reconciled with this inventory.
- Buyer and seller/owner journeys pass end-to-end tests.
- Publication, mandate, offer, deal and commission transitions are enforced server-side.
- Cross-account and cross-role negative tests pass.
- Audit events, document access and bilingual exports are verified.
- No duplicate source-of-truth writes exist across Supabase and Frappe.

No merge to `main`, no change to EGID1, and no production activation is authorized by this planning document.
