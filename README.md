# EGID0 — Frappe-first industrial development platform

**Canonical application:** Frappe Framework v16  
**ERP:** ERPNext v16 + Frappe CRM v16  
**Custom app:** `frappe_app/egid_core`  
**Transactional database:** MariaDB 11.8  
**Canonical branch:** `EGID-UNIFIED-FRAPPE-CORE`

EGID is a centrally governed industrial opportunity, brokerage and project-lifecycle platform. It is not an open self-service listings marketplace.

## Repository layout and ownership

| Path | Purpose | Runtime status |
|---|---|---|
| `frappe_app/egid_core/` | Authoritative EGID Frappe application, DocTypes, APIs, hooks and app assets | Active |
| `frappe_app/egid_core/public/` | Assets packaged and served by Frappe hooks | Active |
| `agent-runtime/` | Optional private AI review/supervision sidecar; not the ERP, not a transactional system of record, and not required to install or run Frappe | Separate optional service |
| `tests/` | Frappe API, permission, security, browser-contract and metadata tests | Active |
| `.github/workflows/frappe-v16-*.yml` | Disposable Frappe v16 + MariaDB runtime and browser acceptance | Active |
| `docs/`, root Markdown files | Architecture decisions, domain contracts, runbooks and evidence | Documentation |

## Architecture boundary

Frappe v16 + ERPNext + Frappe CRM + MariaDB define the sole active business application and transaction model in this branch. Frappe Desk and Frappe Web Portal own the staff and customer-facing workflows. This repository cleanup does not cut over any external legacy preview or production data; any such domain remains on its existing owner-approved writer until a separately approved and tested migration.

React, Vite, Supabase client code, Supabase migrations, standalone preview bundles, and their implementation-specific files are not part of this branch. The preserved source snapshot is on the separate branch `archive/react-supabase-original`; it is not imported, installed, built, or deployed by this Frappe branch.

The optional `agent-runtime/` service is isolated from the Frappe installation. It may communicate only through the approved server-side Frappe identity boundary; it does not own EGID business records and cannot perform business writes, payments, merges, or deployments.

## Development and validation

Use a disposable Frappe v16 Bench with MariaDB and Redis. Follow `frappe_app/TESTING.md`. A passing static check is not runtime acceptance, and a passing CI run is not production certification.

## Safety

- Use synthetic test data only.
- Never modify EGID1, EGID3, or production infrastructure from this repository workflow.
- No dual-write or parallel business backend.
- Do not merge or deploy without explicit approval.
