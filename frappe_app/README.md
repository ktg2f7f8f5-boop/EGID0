# EGID Core — Frappe v16 primary application

EGID Core is the custom Frappe application for the EGID industrial-development platform.

**Target architecture:** Frappe Framework v16 is the complete application shell for the current delivery. Frappe Desk is the staff/administration interface and Frappe Web Portal is the customer/expert interface. React is outside the current implementation scope. The existing React/Supabase preview is legacy reference material only and must not receive new product features.

The accepted target and staged migration rules are documented in `docs/ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md`.

## Current implementation status

The latest verified repository state and remaining release gates are recorded in [`docs/CURRENT_READINESS_2026-12-12.md`](../docs/CURRENT_READINESS_2026-12-12.md). This record distinguishes passing static/build checks from the still-required live Frappe v16/MariaDB runtime validation.

The app currently contains a small first vertical slice, not a complete EGID ERP:

- **EGID Industrial Asset** — industrial land, factories, warehouses, workshops, projects and opportunities; manual location and optional Google Maps share URL; verification and publication are separate.
- **EGID Asset Inquiry** — authenticated customer inquiry linked only to a verified and published asset.
- **Review queue** — restricted to System Manager and EGID Verification Officer.
- **Brokerage queue** — restricted to System Manager and EGID Brokerage Officer.
- **Public catalogue** — returns only verified + published records and a safe field projection.
- **Context API** — authentication, language and role-derived capabilities.
- **EGID AI Operations Desk page** — internal supervision and human review interface.

The module directories are architectural scaffolding. They do not claim that the module's DocTypes, workflows, permissions or screens are implemented.

## Module map

| Module | Scope |
|---|---|
| EGID Core | shared foundation, settings, platform APIs |
| EGID CRM | organizations, customers, contacts, inquiries |
| EGID Assets | industrial asset inventory, verification, publication |
| EGID Brokerage | mandates, viewings, offers, deals, commissions |
| EGID Services | service catalogue, consultations, experts |
| EGID Projects | feasibility, engineering, projects, milestones |
| EGID Finance | payment review, invoices, ledgers, settlements |
| EGID Compliance | licenses, approvals, legal/accounting/tax cases |
| EGID Operations | procurement, labor, logistics, marketing and operations |
| EGID Governance | audit, dictionaries, policies and AI human oversight |

Existing DocTypes remain in their current module path until a tested migration/compatibility change is approved.

## Install into a disposable Frappe v16 Bench

Confirm the Bench is on Frappe v16 and use a clean, disposable test site:

    ./env/bin/pip install -e ./frappe_app
    bench --site <site-name> install-app egid_core
    bench --site <site-name> migrate

Then run Frappe's test runner and browser E2E tests against that installed site. Repository CI validates Python syntax, DocType JSON, frontend adapter syntax, Node contract tests and the legacy Vite preview build. A separate workflow installs EGID into a disposable Frappe v16 + MariaDB Bench, runs migrations and executes app tests. This is runtime evidence, but not production staging or full Desk/Portal browser acceptance.

## Data ownership and migration safety

The existing React preview continues to use its declared Supabase data path until each business domain passes a controlled migration and cutover. Do not enable parallel Frappe writes for the same entity. Frappe/MariaDB is the target transactional system of record after per-domain cutover acceptance. See the ADR for the required reconciliation, rollback and release gates.

## Frontend and portal connection

The browser adapter at `frontend/egid-frappe-client.js` uses same-origin Frappe session cookies and CSRF token for writes. Frappe Desk and Web Portal are the supported user interfaces. GitHub Pages is a static legacy preview and cannot provide authenticated Frappe runtime behavior.

## Roles

The app provisions EGID Client, Verification Officer, Brokerage Officer, Project Manager, Consultant, Expert, Read Only Auditor, AI Operations Manager and AI Agent Supervisor roles idempotently. Do not grant internal Desk roles to customers. Final DocType permissions remain subject to live Frappe permission tests.

## Not production-ready

No Frappe Bench, MariaDB site, reverse proxy, backup policy or live API endpoint has been provisioned by this repository change. Runtime installation, permission/E2E tests, rate limiting, notifications, file/document controls and the remaining EGID modules are still required.

Secrets belong only in private Frappe site configuration or a secret manager. Never commit credentials, session identifiers, runtime bearer tokens or customer data.
