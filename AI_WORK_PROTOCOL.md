# EGID0 — Frappe Engineering Work Protocol

EGID0 is an independent project. EGID1 and EGID3 are separate protected projects and must never be accessed or modified as part of this task.

## Authority and scope
- Work only in `ktg2f7f8f5-boop/EGID0` on the authorized branch `chore/frappe-only-repository-cleanup`, targeting `EGID-UNIFIED-FRAPPE-CORE`.
- Do not create branches, modify `main`, EGID1 or EGID3, merge pull requests, deploy, or change branch protection without explicit owner approval.
- Frappe v16 + ERPNext v16 + Frappe CRM v16 + MariaDB 11.8 are the sole active business application and transactional platform.
- Do not restore React/Vite/Supabase source, dependencies, migrations, build workflows or parallel data writers.
- The optional AI sidecar is isolated and cannot write EGID business records or authorize execution.
- Use synthetic/test data only. Never commit real customer, identity, payment, credential or production data.

## Mandatory engineering checks
1. Read `AGENTS.md`, `README.md`, and `docs/repository-layout.md`.
2. Map Frappe DocTypes, APIs, hooks, permissions, workflows, migrations and tests before editing.
3. Trace every import and file reference before renaming, moving or deleting a path.
4. Verify authentication, Administrator bypass, owner isolation, role escalation, customer data access, official reply approvals, payment evidence controls and audit history.
5. Verify no browser code contains credentials or privileged database access.
6. Check SQL, MariaDB and GIS findings carefully; never apply production DDL or invent coordinates.
7. Add focused regression tests for each meaningful fix.
8. Run available static checks, Frappe tests, disposable MariaDB runtime tests and browser acceptance. Record exact commands, run URLs, commit SHA and exit statuses.
9. Prefer minimal, reversible changes. Do not add dependencies without approval.
10. Do not disable security controls or weaken tests to make CI green.

## Restricted operations
- No production DDL, migration application, data seeding, user/role changes, secret rotation, storage changes, or deployment.
- No destructive mass rewrite, schema redesign, branch deletion or protection changes without explicit approval.
- No merge without explicit approval.

## Required handoff
Create/update a dated Markdown report under `reports/ai/` with:
- Repository, branch, commit SHA and scope.
- Files inspected and changed.
- Findings by severity with exact paths and evidence.
- Fixes made and rationale.
- Exact test/build commands and outcomes.
- Unresolved risks, limitations and owner decisions.
- Next tasks ordered by priority.

Be precise. Distinguish verified facts from assumptions. Never claim completion while required checks remain unverified.
