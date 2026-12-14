# EGID — Field Mapping and First Migration Slice
**Date:** 12 December 2026  
**Branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Status:** Phase 1 mapping; implementation gate remains closed until schema and permission tests pass.

## 1. Verified source evidence

The branch contains eight SQL migration files under `supabase/migrations/`. The available migrations directly establish the following additional source constraints:

- `industrial_properties.license_status`: required text, default `under_review`, allowed values `valid, renewed, renewal_required, expired, unavailable, under_review`.
- `industrial_properties.license_expiry_date`: nullable date.
- `industrial_properties.google_maps_url` and `projects.google_maps_url`: nullable HTTPS Google Maps URL, maximum 2048 characters, host/path allow-list enforced by SQL.
- `payments`: client submission is restricted to a bank-transfer reference, exact pre-set amount/currency, payer ownership, and unverified metadata. A booking can have only one active submitted/under-review transfer.
- `official_replies`: separate from inbound `messages`; status lifecycle is `draft → pending_review → reviewed → approved → sent`, with rejection/withdrawal branches. Author, reviewer, and approver must be distinct where applicable. Client visibility is limited to sent replies for their own request.
- Realtime publication is enabled conditionally for `messages` and `official_replies`.

These are verified migration facts, not a complete dump of the live Supabase schema. The baseline CREATE TABLE migrations, complete foreign-key inventory, and deployed RLS policy snapshot were not present in the inspected migration folder.

## 2. Existing Frappe DocType mapping

### EGID Industrial Asset

| Source / UI field | Frappe field | Mapping / decision |
|---|---|---|
| asset title / property title | `asset_title` | Map after preserving Arabic/English title distinction; current DocType has one title field only. |
| property type | `asset_type` | Enum translation required; source UI values include factory/warehouse/etc. |
| governorate | `governorate` | Direct text mapping; normalize only through an approved dictionary. |
| city | `city` | Direct text mapping. |
| industrial zone | `industrial_zone` | Direct text mapping. |
| transaction type | `transaction_type` | Map to Sale/Lease/Investment; retain original source value in migration audit. |
| area | `area_sqm` | Current Frappe DocType has one area; React editor distinguishes land and built area. This is a schema gap. |
| asking price/currency | — | Missing from current Frappe DocType; must be added before migration. |
| address / Google Maps URL | `location_address`, `google_maps_url` | Present; server validation must match source allow-list and reject non-HTTPS URLs. |
| license status/expiry | — | Source migration proves these fields exist; current Frappe DocType lacks them. Add before migration. |
| verification/publication | `verification_status`, `publication_status` | Workflow controlled by server actions; do not bulk-copy status without a value map and review evidence. |
| submitter/reviewer | `submitted_by`, `reviewed_by`, `reviewed_on` | Map to Frappe User only after identity crosswalk is approved. |

### EGID Asset Inquiry

| Source / UI field | Frappe field | Mapping / decision |
|---|---|---|
| request subject | `subject` | Direct after length/required validation. |
| asset relation | `asset` | Resolve source property UUID to Frappe asset name using a migration crosswalk. |
| client name/email/phone | `contact_name`, `contact_email`, `contact_phone` | Keep contact data private; do not expose in public catalogue. |
| message | `message` | Preserve as inbound inquiry text; never convert into an official EGID reply. |
| request status | `status` | Explicit status mapping required. |
| requester/assignee | `requested_by`, `assigned_to` | Identity crosswalk plus permission tests required. |

## 3. Required schema changes before first live asset migration

1. Preserve bilingual titles and descriptions (Arabic and English) rather than collapsing them into a single field.
2. Add separate land area and built area where applicable; do not map both into one ambiguous `area_sqm`.
3. Add asking price and currency with nullable/undisclosed support.
4. Add license status and expiry with the exact source enum and nullable date semantics.
5. Add source-system identifier and migration batch/reference fields for idempotency and rollback.
6. Add explicit organization/owner relationship and document-level permission tests before moving client records.
7. Align Google Maps URL validation with the source migration's allow-list and length limit.

## 4. First vertical slice and acceptance criteria

**Slice A — industrial asset intake and publication**

- Create/update DocType fields and server validation.
- Implement API create, own-record read, authorized review, publish, pause, and public published-only listing.
- Preserve current Arabic/English UI fields and Google Maps links.
- Enforce: owner cannot self-verify; unverified assets cannot publish; client cannot read another client's draft; internal notes never appear in public API; workflow fields cannot be written directly.
- Add tests for valid/invalid enum values, malformed URLs, missing title/city, invalid areas, unauthorized state transitions, and cross-user reads.
- UI integration is enabled only when the live Frappe API health and capability checks pass; demo preview remains clearly labeled and isolated otherwise.

**Slice B — asset inquiry**

- Bind inquiry to the immutable asset migration crosswalk.
- Enforce requester ownership and role-based staff queue access.
- Test that public users cannot read inquiry records and that status updates are audited.

**No production data migration is authorized by this document.** A separate approved migration window requires backup verification, source/target counts, dry-run reconciliation, idempotency checks, rollback rehearsal, and owner sign-off.

## 5. Known blockers and next actions

| Blocker | Evidence needed | Exit condition |
|---|---|---|
| Full source schema | Baseline schema dump or all original CREATE TABLE migrations | Field/FK inventory complete |
| Deployed RLS state | Export of policies, grants, functions and triggers | Security mapping signed off |
| User identity mapping | Supabase user export metadata and Frappe account plan | Stable, reviewed identity crosswalk |
| Frappe deployment | Staging URL, version, MariaDB version, backups | Health/auth/API smoke tests pass |
| Storage migration | Bucket/object inventory and retention rules | Private file migration design approved |

## 6. Delivery estimate — planning range, not a promise

The following is an engineering effort range for the scope described, assuming one experienced Frappe/Python engineer, one React/TypeScript engineer, part-time QA/security review, an available staging environment, and no major redesign of the existing UI:

| Workstream | Estimated person-days |
|---|---:|
| Close schema/RLS/identity inventory | 4–7 |
| Asset and inquiry schema/API/workflows | 8–13 |
| Identity, organization ownership and permissions | 6–10 |
| Brokerage case-to-deal lifecycle | 12–20 |
| Services, projects, experts, bookings and payment references | 12–18 |
| Messages, official reply approvals and voice evidence | 10–16 |
| React adapter integration, bilingual UI and regression | 8–14 |
| UAT, security, backup/restore and launch hardening | 6–10 |
| **Total** | **66–108 person-days** |

At a two-engineer delivery capacity with QA/security support, the provisional elapsed range is **8–14 calendar weeks** after staging access and schema exports are available. Delays in hosting, data access, identity resolution, or external integrations extend this range.

**Preliminary development budget (EGP): 500,000–1,500,000**, labor only, as a planning envelope rather than a vendor quote. This range is derived from 66–108 person-days (8 working hours/day) and a blended rate assumption of approximately EGP 950–1,750/hour. The hourly assumption is consistent with published 2026 Egypt blended software delivery estimates of USD 20–35/hour and their stated approximate EGP conversion; a separate ERPNext partner rate card published in July 2025 lists EGP 800–1,300/hour for customization/UI work. These are third-party market indicators, not binding offers and not a guarantee of availability or quality. The final number requires written offers against the same scope and acceptance criteria.

The budget worksheet must separate: (a) one-time engineering, (b) independent QA/security, (c) hosting/MariaDB/backups, (d) private file storage/egress, and (e) domain/email/monitoring. Hosting and recurring service charges are excluded from the labor envelope until a deployment design and vendor quotes are selected. Keep a 15% contingency outside the base estimate for scope and integration uncertainty; do not spend it without owner approval.

Reference benchmarks (accessed 12 Dec 2026):
- Egypt 2026 blended software delivery rate: USD 20–35/hour, approximate EGP conversion and methodology notes: https://www.matrixmindsit.com/en/blog/software-development-rates-egypt-2026
- ERPNext partner published EGP rate card (July 2025): https://www.erplexsolutions.com/project/pricing/

## 7. Release gate

No merge to `main`, no change to `EGID1`, and no live customer-data cutover until all slice acceptance tests, security checks, staging UAT, backup/restore rehearsal, and explicit owner approval are recorded.
