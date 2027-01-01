# EGID Core — Frappe v16 primary application

EGID Core is the authoritative custom Frappe application for the EGID industrial-development platform.

**Runtime:** Frappe Framework v16 + ERPNext v16 + Frappe CRM v16 + MariaDB 11.8.  
**Application package:** `frappe_app/egid_core`.

Frappe Desk is the staff/administration interface; Frappe Web Portal is the customer/expert interface. The application owns EGID business records, permissions, workflows, APIs, and the deployable assets under `egid_core/public/`. The customer portal uses self-hosted Cairo WOFF2 subsets in `egid_core/public/fonts/`; `MANIFEST.in` includes these files and their OFL license in the Frappe source distribution.

## Current implementation status

What exists, with its evidence and what is missing: [`docs/PROJECT_REGISTER.md`](../docs/PROJECT_REGISTER.md) and [`docs/EGID_ACCEPTANCE_REGISTER.md`](../docs/EGID_ACCEPTANCE_REGISTER.md). Nothing was accepted on a running site yet.

All customer and staff UI, web templates, Desk pages, controllers, JavaScript and CSS are part of this Frappe application package. There is no separate root-level frontend.

## Runtime validation

The `frappe-v16-runtime-checks` workflow installs EGID into a disposable Frappe v16 + MariaDB + Redis Bench and runs migrations and app tests.

The `frappe-v16-browser-e2e` workflow starts the Frappe web server, provisions a disposable Website User with only the EGID Client role, and runs Chromium checks for guest denial, client login, owner-scoped portal response, and Arabic/English RTL/LTR switching.

These are temporary CI environments. They do not create a persistent public preview or production service. Browser acceptance is valid only when the workflow completes successfully and its evidence artifact is available.

## Data ownership and migration safety

Frappe/MariaDB is the sole transactional model for this Frappe application and branch. This does not cut over any external legacy preview or production data; those domains remain on their existing owner-approved writer until a separately approved and tested migration. No React/Vite/Supabase application files, packages, migrations or workflows belong in this branch. The original non-Frappe source snapshot is preserved in the private archive repository for historical reference only; it is not a runtime dependency.

A future data migration requires inventory, field mapping, stable IDs, rehearsal, reconciliation, permission tests, rollback and explicit acceptance.

## Roles

The app provisions EGID Client, Verification Officer, Brokerage Officer, Project Manager, Consultant, Expert, Read Only Auditor, AI Operations Manager and AI Agent Supervisor roles idempotently. Do not grant internal Desk roles to customers. Final DocType permissions remain subject to live Frappe permission tests.

## Not production-ready

The repository does not provision a persistent Bench, reverse proxy, backup policy or public live API endpoint. What has to happen first is in [`docs/OPERATIONS_RUNBOOK.md`](../docs/OPERATIONS_RUNBOOK.md).

Secrets belong only in private Frappe site configuration or a secret manager. Never commit credentials, session identifiers, runtime bearer tokens or customer data.
