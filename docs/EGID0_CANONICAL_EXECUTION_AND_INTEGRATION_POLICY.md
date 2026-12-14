# EGID0 — Canonical Execution & Integration Policy

**Status:** Governing project instruction  
**Effective date:** 2026-12-13  
**Canonical repository:** `ktg2f7f8f5-boop/EGID0`  
**Canonical integration branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Target:** Frappe Framework v16 + Frappe CRM v16 + ERPNext v16  
**Primary UI:** Existing native EGID V16 portal/Desk implementation (HTML, CSS and Vanilla JavaScript)

## 1. Absolute repository boundary

1. All implementation, integration, fixes, tests, documentation and release preparation for this work must be committed inside **EGID0**.
2. Do not create, update, merge into, or publish working branches in any repository outside EGID0.
3. Do not modify EGID1. Do not treat EGID3 as an implementation target.
4. Other repositories and supplied artifacts may be read strictly as reference/evidence when needed to identify a missing capability. Their code is not authoritative until reviewed, adapted and tested in EGID0.
5. Do not create new branches for routine integration. Continue on the existing `EGID-UNIFIED-FRAPPE-CORE` branch and use only existing EGID0 branches/PRs where necessary.
6. Do not merge into `main`, deploy production, change hosting/domain, or alter external production data as part of this integration without separate explicit authorization.

## 2. Authority and source-of-truth order

When documents, branches, prototypes or code disagree, apply this order:

1. This policy for repository boundaries and execution rules.
2. The accepted V16 implementation and its current Frappe DocTypes, APIs, permissions, workflows and tests.
3. The fixed RC7 reference and its V16 parity registers for approved product content, workflows and visual/interaction requirements.
4. The V29 reference for selective navigation and interaction improvements only.
5. Other EGID0 PRs and branches as candidate implementation work, after conflict and regression review.
6. External repository branches and static prototypes as read-only evidence, never as direct deployment sources.

A document describing an implementation is not proof that the implementation exists. A file, endpoint, DocType or passing static test is not proof that the end-to-end user journey works.

## 3. Architecture and interface invariants

- Frappe v16 is the target application and operational system of record.
- Keep the existing EGID V16 interface and its identity. Do not replace it with V4, a static demo, or a parallel application.
- No React, JSX, Vite React app, duplicate router, duplicate database, browser-local operational persistence, or dual-write path may be introduced.
- Use native Frappe Desk for staff and the existing Frappe Web Portal for customers/experts.
- Preserve Arabic/English, RTL/LTR, responsive/mobile safe areas, light/dark theme, print/export, role-aware navigation and the existing visual language.
- Preserve Frappe permissions, owner scoping, approval gates, audit history and publication controls. UI visibility is never an authorization boundary.
- Industrial brokerage remains the core entry point. EGID controls verification and publication; this is not an open self-service marketplace.
- Do not invent prices, commissions, durations, coordinates, measurements, approvals, live providers or service availability.
- GIS/PostGIS enhancements must not block delivery of unrelated core functions. Unverified geometry must remain visibly unverified.

## 4. Integration rule: preserve and adapt, never copy blindly

For every candidate feature or asset:

1. Identify its source file, commit, purpose and evidence.
2. Check whether EGID0 already has the same capability under a different DocType, API or workflow.
3. Reuse the existing EGID0 implementation where it is sound; do not create duplicate endpoints, records, roles, routes or state machines.
4. Port only the missing behavior and required content, adapting naming, schema, permissions, audit and UI integration to `egid_core`.
5. Add/update focused unit, contract, static and Frappe runtime tests.
6. Verify Arabic/English and role boundaries, plus the full user journey where practical.
7. Record the source, destination, adaptation, test evidence and residual gap in the parity register.
8. Keep draft content unpublished until an authorized human reviewer approves it.

Do not merge a PR solely because it is green. Inspect changed files, shared-file overlap, merge base, workflow results and runtime effects first. Resolve overlaps deliberately; preserve newer accepted behavior and combine compatible changes.

## 5. Required delivery order

1. Establish a clean, reproducible Frappe v16 installation/migration/runtime baseline.
2. Complete the V16 customer journey from entry and opportunity discovery through inquiry, project, service request, consultation, brokerage and follow-up.
3. Reconcile RC7 content: stages, optional extensions, services, workflows, opportunity detail, CAD/map evidence, dictionaries and document templates.
4. Integrate the customer guide and internal assistant with canonical Frappe data and strict public/staff separation.
5. Add missing expert availability, session booking and notifications only after mapping them to existing request/consultation records and avoiding duplicate booking systems.
6. Complete administration, review queues, audit, reporting, bilingual print/export and mobile/browser acceptance.
7. Validate a complete lifecycle journey with test accounts and isolated test data.
8. Only then prepare a release candidate and a separately authorized deployment.

## 6. Definition of done

A capability is **implemented** only when the required UI, server API, DocType/data model, permission checks, workflow transitions, error/empty/loading states and tests exist.

A capability is **runtime-verified** only when it has passed the relevant Frappe v16 + MariaDB installation/migration and runtime tests, plus a representative end-to-end journey.

A release is **ready to operate** only when runtime verification, client/staff role tests, bilingual/browser acceptance, backup/recovery and operational configuration are complete. GitHub Pages success proves only a static preview build/deployment; it does not prove that Frappe, MariaDB, workers, authentication or production services are running.

Use explicit statuses everywhere: `Implemented`, `Runtime verified`, `Pending review`, `Unavailable`, `Coming soon`, `Blocked`, or `Not in scope`. Never label a feature complete based only on a reference document or code presence.

## 7. Immediate integration register

- PR #90 was merged into `EGID-UNIFIED-FRAPPE-CORE` on 2026-12-13. Its merge commit is recorded in GitHub; its post-merge static, Frappe runtime and Pages workflows must be checked to completion before treating the merge as validated.
- PR #86 remains unmerged. It adds a bilingual 15-service catalogue, draft-only idempotent seed, public published-service projection, client integration and tests. Four files overlap with PR #90: `frappe_app/egid_core/install.py`, `frontend/egid-frappe-client.js`, `frontend/egid-frappe-workflows.js`, and `tests/egid-frappe-assets.test.mjs`. Integrate the non-overlapping files and reconcile these four shared files manually against the current branch. Do not force-merge the stale PR head.
- EGID3 expert-session and availability work is reference material only until its DocTypes, roles, notifications, booking constraints and tests are adapted to the existing EGID0 request/consultation model. Do not copy a parallel application or create duplicate booking records.
- The fixed RC7 and V16 parity documents remain requirements registers, not evidence that every listed capability is complete.

## 8. Change control and reporting

Before any merge or release, record:
- target EGID0 branch and exact base/head commit SHAs;
- changed files and overlap resolution;
- workflow run URLs and final conclusions;
- runtime test scope and result;
- known gaps and blockers;
- whether the action changes a preview, test environment or production system.

Do not report success while a workflow is running. Do not claim live operation without a confirmed Frappe site and database. Keep all progress and evidence inside EGID0 documentation and commit history.


## 2026-12-13 integration register update — canonical service catalogue

The non-merged PR #86 was reconciled manually into this existing EGID0 branch; the PR itself remains unmerged and must not be merged wholesale because its base is stale and its API/frontend changes overlap the post-PR #90 core.

Integrated on this branch:
- Packaged the canonical bilingual 15-service seed at `frappe_app/egid_core/egid_services/service_catalog_seed_ar.json`.
- Added English deliverables and limitations fields to the existing `EGID Service Catalog Item` DocType.
- Added an idempotent missing-record-only seed to `install.py::after_migrate`; existing records and editorial/review decisions are not overwritten. Imported records are Draft, Noindex and `قيد الإعداد`.
- Extended the existing `rc7_catalog.get_published_service_catalog` projection rather than creating a second public catalogue API.
- Added the live-mode bilingual catalogue/detail rendering to the existing Frappe workflow client, using the existing API route. Static demo content remains hidden only in configured live mode.
- Added Frappe runtime coverage for 15 bilingual records, idempotency and preservation of existing edits.

Validation is pending on the latest branch head; do not mark this integration complete until static checks and Frappe v16 + MariaDB runtime tests pass. GitHub Pages remains a static preview only. No publication, production deployment, external repo changes or branch creation was performed.

## 2026-12-14 architecture decision — dormant Customer Account Hub and Company Product Store

The founder-approved direction is recorded in `docs/EGID0_FUTURE_CUSTOMER_HUB_AND_COMPANY_STORE.md` and the declarative registry `frappe_app/egid_core/config/egid_future_modules.json`.

- The existing **حسابي / My Account** destination is active and vital; preserve its prominent central bottom-navigation position and all current account functions. Future consolidation must compose existing owner-scoped EGID records without duplicating customer, project, request, consultation, brokerage, document or payment records.
- The **Company Product Store** is an experimental preview reachable from **المزيد** only, using the existing role-aware navigation gate. Its preview may show illustrative categories and clear preview/coming-soon labels; operational catalogue APIs, supplier/product records, inquiries, orders, checkout and payment processing remain disabled.
- Do not treat Account and Store as equally dormant: Account is active; Store is preview-only. No new primary tab is authorized for Store.
- Preserve the existing authenticated `/egid-portal` and its current behavior; the Account destination does not replace or interrupt the portal.
- Supplier self-service publication and open marketplace behavior are not allowed. Public product publication requires EGID review.
- Added a Frappe test that asserts Account remains active, Store remains preview-only, and the existing portal is preserved.
- Confirmed the static V16 shell already places Account in the center of the five-item bottom navigation and lists Store under More; `canSee("store")` inherits the role's More permission. Added focused static regression coverage for this behavior.
- Activation requires a separate explicit decision and completion of the mapping, security, bilingual UX, lifecycle, and Frappe v16 runtime acceptance gates in the future-modules design document.

This is an architectural reservation and dormant configuration only. It does not claim that the Account Hub or Store is implemented or operating. No production deployment, external repository modification, or branch creation was performed.


## 2026-12-14 financial boundary decision — external payment and collection only

EGID is not a payment processor, collection channel, wallet, escrow service, or banking interface. All payments and collections occur outside EGID.

- Prohibited in EGID: payment gateway/SDK integrations, checkout, payment links, card/bank forms, initiation of transfers, wallet balances, bank/card account identifiers, credentials, PINs, OTPs, CVVs, payment tokens, gateway sessions/webhooks, and sensitive payment-channel details.
- Permitted customer-facing financial summary, subject to role and owner scope: amount due, amount paid, remaining balance, due date, and neutral status (unpaid/partially paid/paid/under review).
- The owner (System Manager) and authorized EGID Finance Officers may record external settlements inside EGID: full or partial instalments, amount/date/currency, a settlement document or statement, or a documented manual confirmation such as "Paid". Multiple instalments must remain separate append-only records and roll up to amount paid and remaining balance.
- Evidence files are permitted only when they are settlement receipts/statements relevant to the transaction, stored privately and visible only to authorized finance/owner roles. A manual confirmation without a file must include a reason/note and the recording actor/time.
- Every entry and reconciliation must be audited with actor, timestamp, reason, and prior/new summary values. Customers have read-only access to their own financial summary and do not submit payment references or proof.
- Continue to prohibit card images, full bank-account credentials, passwords, PINs, OTPs, CVVs, payment tokens, gateway sessions, and unrelated sensitive bank documents. Do not expose bank/card identifiers or credentials in customer views.
- This boundary applies to brokerage, consultations, services, products, suppliers and all future commercial flows. A store inquiry or quotation must never imply in-platform checkout or collection.

This is a security and privacy boundary, not merely a dormant feature flag. No payment-processing integration is authorized.
