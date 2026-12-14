# EGID3 → EGID0 Frappe Reuse Audit

**Date:** 2026-12-14  
**Destination:** `ktg2f7f8f5-boop/EGID0`  
**Working branch:** `codex/egid0-egid3-frappe-reuse-audit-20261214`  
**Base:** `EGID-UNIFIED-FRAPPE-CORE`  
**Source repository:** `ktg2f7f8f5-boop/EGID3`

## Executive decision

EGID0 remains the implementation and system-of-record repository. EGID3 was inspected as a read-only source. Its Frappe app is named `egid`, while EGID0's current app is `egid_core`; their DocType names, role names, API namespaces, data models, and portal mounting strategies are not interchangeable.

**Do not copy the EGID3 app directory over `frappe_app/egid_core`, and do not merge the EGID3 branches wholesale.** That would introduce duplicate domain models and conflicting authorization semantics.

The EGID0 V16/Frappe foundation already supersedes several EGID3 components. The safe result is to retain EGID0's implementation and port only verified requirements or missing workflows after adapting them to EGID0's canonical DocTypes and roles.

## Repositories and source revisions inspected

### EGID3

- Default branch: `codex/egid3-phase3-foundation`.
- PR #3 is merged into that branch and contains the initial Frappe app scaffold, DocTypes, APIs, permissions, audit hooks, and ERPNext handoff.
- `codex/egid-native-frappe-no-react` is the source branch for PR #5 (closed without merge); it contains the no-React architecture decision and Frappe Website mounting changes.
- `codex/egid3-fix-frappe-bridge-auto-config` is the source branch for open draft PR #6; it contains health-gated same-origin bridge configuration and a pending investor-registration workflow.
- `codex/uv4-opportunity-gis-recovery` is the source branch for draft PR #4; it is a static V4/UV4 map reference, not a live Frappe deployment.

### EGID0

- Selected Frappe integration base: `EGID-UNIFIED-FRAPPE-CORE`.
- PR #90 is merged into this base and consolidates the V16 customer guide, RC7 content parity, controlled Frappe endpoints, and selective V29 navigation improvements.
- EGID0's application root is `frappe_app/egid_core`; its browser integration is `frontend/egid-frappe-client.js` and `frontend/egid-frappe-workflows.js`.

## Reuse and reconciliation matrix

| EGID3 source | EGID0 equivalent / finding | Decision |
|---|---|---|
| `egid/hooks.py`, `egid/permissions.py` | `frappe_app/egid_core/hooks.py`, `permissions.py` already define EGID roles, owner-scoped queries, document checks, staff-only finance records, and customer comment restrictions. | Do not copy. Preserve EGID0's stronger and current policy model. |
| `egid/api/assets.py` | `egid_core.api.v1.assets` provides verified/published filtering, explicit public projection, coordinate provenance, CAD calibration and boundary-review gates. | Do not copy. EGID0 is more complete; retain its verification and publication gates. |
| `egid/api/portal.py` | EGID0 has its own 15-service bilingual catalogue, publication workflow, customer guide and Frappe-backed read-only content APIs. EGID3's original list has 13 service entries. | Do not copy the catalogue or portal API. EGID0's 15-item canonical catalogue wins. |
| `egid/api/journey.py` | EGID0's canonical `EGID Project` lifecycle has 14 stages, project-linked domain records, responsibilities and controlled workflows. EGID3 uses a separate 13-stage `Investor Journey` model. | Reuse only workflow concepts if a genuine gap is found; do not add a parallel journey DocType. |
| `egid/api/appointments.py` | EGID0's `EGID Service Request` workflow already supports 60-minute consultation requests, slot validation, finance-only settlement evidence, and manual confirmation. | Do not copy; reconcile any missing site-visit scheduling requirement against the existing request model first. |
| `egid/api/expert_sessions.py` | EGID0 has EGID Expert and Consultant roles and service-request workflows, but no confirmed equivalent expert-session scheduling contract was established in this audit. | Candidate for a later, separately scoped adaptation. Do not import the EGID3 file unchanged. |
| `egid/api/registration.py` and `Investor Registration Request` DocType | EGID0 already has the native `egid_core.api.v1.onboarding` API, `EGID Client Onboarding` DocType, and `/egid-register` Website page. Its model uses `EGID Client` and `EGID Verification Officer`; applicants use a pre-existing Frappe Website User, and approval grants only the EGID Client role. EGID3 uses separate `EGID Investor`, `EGID Reviewer`, and `Investor Profile` models. | Do not copy EGID3 registration code or DocTypes. EGID0's onboarding is canonical; PR #92 hardens it with rate limits, independent contact deduplication, private status tracking, strict transitions, native Desk review actions, and suspend/reinstate controls. |
| `egid/api/health.py` | EGID0's `egid_core.api.v1.health.get_health` also checks database availability and returns a minimal readiness response. | Do not copy. |
| `frontend/egid-api-adapter.js`, `egid-v4-frappe-bridge.js` | EGID0's client enforces same-origin requests, session cookies, CSRF on writes, timeouts, and explicit API methods. The V16 client does not use the EGID3 V4 adapter contract. | Do not add a second adapter or mount the V4 shell. Retain the existing V16 client. |
| `egid/www/index.html` | EGID3 mounts the V4 static shell at the Website root. EGID0's target is the V16 UI and its native EGID portal route. | Do not transplant or replace the V16 interface. |
| EGID3 Frappe CI and Website mount tests | EGID0 already has its own Frappe v16/MariaDB workflow and static/runtime checks. | Reuse test ideas only where they close a demonstrated gap; do not duplicate CI pipelines. |

## EGID3 patterns retained as engineering requirements

1. Frappe v16 remains the backend authority for identity, authorization, DocTypes, workflows, audit, and persistence.
2. Keep the customer-facing EGID UI as the existing V16 experience; use Frappe Desk for staff operations and native Frappe portal routes only where they are already part of EGID0.
3. No React, React DOM, JSX, React router, or React build pipeline.
4. Browser code must not duplicate business rules or grant permissions. All writes remain validated by server-side Frappe methods.
5. Backend connectivity must be health-gated. A failed health probe must never enable live account, asset, brokerage, or service actions.
6. Public endpoints must return explicit allowlisted fields and published/approved records only.
7. A registration request must remain pending until an authorized human reviewer approves it. Submission must not create a user, grant a role, or accept passwords/role fields.
8. Reviewer approval must provision only the intended customer role and must be covered by authorization, duplicate, rollback, and account-linkage tests.
9. Keep original source evidence and approval status distinct from calculated or unverified property geometry.

## Priority port plan

### P0 — Registration lifecycle hardening and closure (implemented in PR #92)

EGID0's existing onboarding model was retained and completed in place:

- Frappe native Website User signup remains the account-creation mechanism; creating a login account alone does not grant EGID Client access.
- Guest submission creates only a pending application and requires explicit privacy consent; it never creates a User, accepts a password, or grants a role.
- Human verification is mandatory before approval; approval is allowed only from Under Verification and only for an enabled Website User whose submitted contact values match.
- Only the `EGID Client` role is granted. Internal System Users are rejected.
- A one-time tracking token is returned to the applicant and stored only as a hash; status lookup reveals no internal review data.
- IP/contact rate limits and independent email/phone duplicate checks protect the public endpoint.
- Native Frappe Desk actions support verification, approval, rejection, suspension, and reinstatement; server-side authorization remains authoritative.
- Application data and workflow fields are locked against direct edits outside authorized server methods.
- Runtime tests cover the guest, reviewer, approval, mismatch, least-privilege, and tracking-token contracts.

### P1 — Expert session scheduling

Compare the EGID3 expert-session lifecycle with EGID0's current request and consultation records. If needed, adapt the scheduling and conflict-detection behavior onto EGID0's canonical service-request/project links and roles. Do not create a duplicate investor or service-request hierarchy.

### P2 — Integration contract regression

Add only missing tests around same-origin configuration, health-gated feature activation, packaged asset paths, and source/packaged script parity. Preserve EGID0's current client and route architecture.

## Safety and non-regression constraints

- EGID0 is the only destination for implementation.
- EGID3 was read-only during this audit; no EGID3 files, branches, or pull requests were changed.
- EGID1 remains untouched.
- Keep the V16 UI; do not replace it with V4/UV4.
- No React.
- Do not copy unverified Plot 18 coordinates, demo users, sample appointments, fake supplier offers, browser-local financial state, or legacy one-anchor geometry.
- Do not change live customer data, production database state, hosting, or deployment as part of this source reconciliation.
- Do not claim a runtime installation or browser acceptance test unless the corresponding CI/runtime evidence is available.

## Validation status

This document records the source-level audit and the EGID0-native registration closure in PR #92. EGID3 remained read-only. The static checks and preview build passed for PR #92; the Frappe v16 + MariaDB runtime workflow is the merge gate. Merging into `EGID-UNIFIED-FRAPPE-CORE` publishes the tested source on that integration branch, but does **not** deploy a live Frappe site or migrate a production database. A live-site rollout still requires an authorized Frappe host and deployment operation.
