# EGID Core — Frappe v16 primary application

EGID Core is the custom Frappe application for the EGID industrial-development platform.

**Accepted target:** Frappe Framework v16 is the primary application shell and business-logic backend. Frappe Desk serves internal staff; Frappe Web Portal serves clients, investors and approved experts. React is reserved for approved specialist experiences and does not own duplicate business rules.

## Current verified foundation
The main-synced Frappe foundation currently contains 12 DocTypes covering:
- organizations, organization memberships and investor profiles;
- industrial property preview records and service requests;
- industrial projects, phases and tasks;
- expert providers and consultation bookings;
- payment references and audit events.

The original Frappe v16 vertical slice also defines `EGID Industrial Asset`, `EGID Asset Inquiry`, the internal AI Operations page and versioned APIs. These are being reconciled with the current 12-DocType foundation. Do not create duplicate canonical records or enable both asset models for writes before the approved field mapping and migration tests are complete.

## Module map

| Module | Scope | Current state |
|---|---|---|
| EGID Core | shared foundation, context APIs, common services | active foundation |
| EGID CRM | organizations, customers, contacts, inquiries | scaffold; core organization DocTypes currently in EGID Core |
| EGID Assets | industrial assets, verification, publication | scaffold; asset DocType reconciliation pending |
| EGID Brokerage | mandates, viewings, offers, deals, commissions | scaffold; lifecycle implementation pending |
| EGID Services | service catalogue, consultations, experts | scaffold; partial DocTypes in EGID Core |
| EGID Projects | feasibility, engineering, projects, milestones | scaffold; partial project DocTypes in EGID Core |
| EGID Finance | payment review, invoices, ledgers, settlements | scaffold; payment-reference foundation exists |
| EGID Compliance | licenses, approvals, legal/accounting/tax cases | scaffold |
| EGID Operations | procurement, labor, logistics, marketing and operations | scaffold |
| EGID Governance | audit, dictionaries, policies and AI human oversight | scaffold; audit foundation exists |

The module directories are architectural scaffolding until their DocTypes, controllers, permissions, workflows, tests and migration gates are implemented. Do not infer module completeness from its presence in `modules.txt`.

## Install into a disposable Frappe v16 Bench

From the repository root, use a disposable Bench only:

```bash
bench get-app egid_core <repository-url>
bench --site <disposable-site> install-app egid_core
bench --site <disposable-site> migrate
bench --site <disposable-site> run-tests --app egid_core
```

The CI compatibility matrix provisions disposable Frappe/MariaDB environments. A passing CI job validates that isolated matrix only; it does **not** claim that Frappe has been installed on production, and it does not establish a live production install, production data migration, domain cutover, or browser acceptance.

## Operating rules
- Frappe/MariaDB is the target transactional source of truth after per-domain cutover acceptance.
- Supabase remains the current writer for existing preview domains until each domain is migrated and accepted.
- No dual writes, live migration execution, or production deployment from this repository workflow.
- Authorization and workflow transitions are server-side; sensitive actions require audit and human approval.
- GIS/PostGIS and CAD calibration remain deferred and must not block the core operating model.

See `docs/ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md` and `docs/EGID_RECONCILIATION_STATUS_2026-12-12.md` for the authoritative architecture and checkpoint.
