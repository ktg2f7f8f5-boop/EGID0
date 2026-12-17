# EGID0 — Frappe v16 Engineering Handoff

## Repository and branch
- Repository: `ktg2f7f8f5-boop/EGID0`.
- Canonical target: `EGID-UNIFIED-FRAPPE-CORE`.
- Current authorized working branch: `chore/frappe-only-repository-cleanup` (PR #104).
- Never modify EGID1, EGID3, or `main`.
- Do not create branches, merge, deploy, or mutate production infrastructure without explicit owner approval.

## Accepted technical baseline
- Frappe Framework v16.
- ERPNext v16.
- Frappe CRM v16.
- MariaDB 11.8 for transactional data.
- Custom application: `frappe_app/egid_core`.
- Frappe browser assets: `frappe_app/egid_core/public/`.
- All browser UI, templates, controllers and assets are owned by `frappe_app/egid_core/`; there is no separate root frontend.
- Optional isolated AI review sidecar: `agent-runtime/`; it is not required to install or run the Frappe application.

## Work protocol
1. Read root `AGENTS.md`, `README.md`, and `docs/repository-layout.md`.
2. Confirm current branch, PR, commit SHA and clean/dirty state.
3. Inspect the exact implementation, paths, imports, DocType JSON, hooks, workflows and tests before changing code.
4. Frappe owns all EGID business records, permissions, workflows and transactional operations.
5. Do not add React, Vite, Supabase, Node application manifests, SQL migration stacks, or parallel business backends.
6. Keep browser assets vanilla JavaScript/CSS and same-origin. Only explicitly registered files under the Frappe app public directory are deployed assets.
7. Keep all consequential actions behind server-side authorization and human approval.
8. Use synthetic data only; do not access production credentials, customer data or production database.
9. Run relevant static tests, disposable Frappe v16/MariaDB runtime tests and browser acceptance. Report actual outputs and exact workflow URLs.
10. Make minimal, reversible changes on the authorized working branch. Do not merge.

## Required review areas
- Frappe app installation, migrations and package contents.
- DocType metadata/controller consistency and field validation.
- Role permissions, owner scoping and Administrator bypass.
- Portal authentication, guest denial, customer data isolation.
- Arabic RTL / English LTR, mobile behavior and accessibility.
- Brokerage, service, expert, project and finance approval boundaries.
- GIS coordinate provenance; never invent coordinates or substitute zero for missing data.
- Backup/restore, auditability and staging acceptance.

## Handoff format
Report: branch, base/head SHA, changed paths, reason for each change, tests and CI URLs, passed/failed/pending status, unresolved risks, and owner approvals required. Never claim a workflow passed unless the exact commit's run completed successfully.
