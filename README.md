# EGID0 — Frappe-first industrial development platform

**Active application:** Frappe Framework v16 + ERPNext v16 + Frappe CRM v16  
**Custom app:** `frappe_app/egid_core`  
**Target transactional database:** MariaDB 11.8  
**Active branch:** `EGID-UNIFIED-FRAPPE-CORE`

EGID is a centrally governed industrial opportunity, brokerage and project-lifecycle platform. It is not an open self-service listings marketplace.

## Active repository layout

- `frappe_app/egid_core/` — authoritative EGID Frappe application.
- `frappe_app/setup.py`, `frappe_app/requirements.txt` — Python app packaging and runtime dependencies.
- `frontend/` — same-origin Frappe browser adapters and approved Frappe experience assets only.
- `agent-runtime/` — isolated internal AI-agent runtime; it is not the system of record.
- `docs/` — architecture decisions, domain contracts and operating runbooks.
- `tests/` — Frappe-focused contract tests and disposable-runtime checks.
- `.github/workflows/frappe-v16-*.yml` — disposable Frappe v16 + MariaDB runtime and browser acceptance.

## Legacy isolation

React, Vite, Supabase client code, Supabase SQL migrations, old standalone previews and their historical tests have been moved under `legacy/react-supabase/`. They are retained for reference, migration reconciliation and design recovery only. They are not installed, built, imported, deployed, or used as an active EGID runtime.

Do not restore a legacy dependency or create a parallel writer. Supabase migration files are historical evidence only; no production Supabase schema or data was changed by this repository cleanup.

## Development and validation

Use a disposable Frappe v16 Bench with MariaDB and Redis. Follow `frappe_app/TESTING.md`. CI validates Python sources, Frappe adapters, DocType metadata, and the disposable Frappe runtime/browser journeys. A passing CI run is not production certification.

## Safety

- Use synthetic test data only.
- Never modify EGID1 or production infrastructure from this repository workflow.
- No dual-write between legacy services and Frappe.
- Do not merge or deploy without explicit approval.
