# EGID0 Frappe Foundation — Engineering Review

**Scope:** `EGID0` only; branch `codex/egid-core-frappe-mariadb`; PR #57.  
**Review snapshot:** 2026-12-09.  
**Status:** Pilot foundation; not approved for production or merge.

## 1. Verified repository scope

The branch contains a Frappe app named `egid_core` with nine DocTypes:

- Industrial Property
- Industrial Project
- Project Phase
- Project Task
- Service Request
- Investor Profile
- Organization
- Expert Provider
- Audit Event

The permission hooks are registered in `hooks.py`. The frontend has an optional catalogue backend selector and the example environment keeps Supabase as the default. The compatibility workflow provisions disposable MariaDB-backed sites for Frappe 15 and 16.

At the inspected PR snapshot, #57 was open and draft, with 122 commits, 68 changed files, 2,975 additions and 39 deletions. GitHub reported `mergeable_state: dirty`; the supplied snapshot does not establish the exact ahead/behind count, so no ahead/behind figure is asserted here.

## 2. Runtime findings from GitHub Actions

The first runtime attempt reached both disposable Bench installations and MariaDB-backed site creation. The Frappe 15 test run executed 26 tests and reported 5 errors and 2 failures. The Frappe 16 run executed 26 tests and reported 7 failures.

Root causes confirmed in logs and source:

1. **Select options encoded incorrectly:** `service_request.json` stored literal double-escaped `\\n` sequences. Frappe consequently parsed the entire options string as one option and rejected `Other`.
2. **Finance write-policy contradiction:** the test explicitly expects EGID Finance to be read-only for Service Requests, but the permission hook granted write access and the DocType permission matrix also granted write access.
3. **Audit Event was not append-only at the document lifecycle boundary:** the test used `insert(ignore_permissions=True)`, which bypasses role permissions. The controller had no `before_insert` guard, so direct insertion succeeded.
4. **Frappe 16 test services were incomplete:** Bench Redis on port 13000 was not running when the test runner attempted to use it.

## 3. Changes made in this remediation

- Corrected Service Request Select options to contain real newline-separated options.
- Aligned Service Request role permissions with the existing test policy: EGID Operations can write/create; EGID Brokerage and EGID Finance are read-only in this DocType.
- Restricted the server-side Service Request mutation hook to EGID Operations.
- Added a server-side `before_insert` guard to Audit Event. A dedicated non-whitelisted `record_audit_event` helper provides the trusted server-code path and restores the request flag in a `finally` block.
- Updated the compatibility workflow to start Bench services and wait for Redis cache readiness before running Frappe tests.

These changes are committed to the feature branch. They are **not yet proven fixed** until the new GitHub Actions run passes both matrix jobs.

## 4. Security and data-model gaps still open

- Customer Service Request isolation is based on document owner. This is not equivalent to organization membership or organization-level tenancy.
- `Service Request.organization` is currently a Data field, not a Link to Organization.
- Organization permissions grant broad visibility to internal roles; no explicit User–Organization membership model is present.
- Internal role policy needs a signed-off matrix per DocType and operation. The current code and DocType permission declarations had conflicting rules; this review aligns only the tested Service Request policy.
- Audit Event append-only behavior now blocks direct inserts through the DocType controller, but production-grade audit integrity still needs tests for updates, deletes, imports, background jobs, and privileged server code.
- The public catalogue must be tested for field-level leakage, guest access, pagination, and failure/fallback behavior before it is enabled outside an isolated preview.

## 5. Functional scope not demonstrated by this branch

The current nine DocTypes form a foundation, not the full industrial transaction lifecycle. This branch does not demonstrate a complete deal room and brokerage lifecycle, appointment slot conflict prevention, temporary owner approval queue, or commission/invoicing calculations. Any proposed commercial rates or payment periods must be treated as business requirements awaiting written approval, not as implemented rules.

## 6. Architecture recommendation

**Recommendation: keep Frappe as an isolated back-office/workflow pilot for now; do not replace the current production-facing data path or declare MariaDB the spatial system of record.**

Frappe is a good fit for role-governed operational records, approvals, assignments, audit trails, and future ERP-style workflows. The current Supabase-backed portal should remain the active catalogue path until the Frappe runtime, permissions, data model, and migration are verified.

For industrial land and zone GIS, PostGIS provides native geometry/geography types, coordinate reference identifiers, spatial predicates, and GiST spatial indexes. These are useful capabilities for polygon containment, intersections, distance/radius searches, and coordinate transformations. This is a capability-based reason to prefer a PostgreSQL/PostGIS spatial store if those queries are central; it is not proof that the current MariaDB implementation cannot meet any GIS requirement. Benchmark the actual EGID query set before choosing a separate spatial service or changing the primary database.

Avoid dual-writes. Before production, define one authoritative owner for each business aggregate, a transactional integration/outbox strategy, stable IDs, retry/idempotency rules, reconciliation, backup/restore, and an auditable migration plan.

### Decision gates before merge or production

1. Both Frappe 15/MariaDB 10.11 and Frappe 16/MariaDB 11.8 runtime jobs pass.
2. CI, type-check, frontend build, security tests, and packaging all pass on the final head SHA.
3. Customer, staff-role, organization-membership, guest-catalogue, and audit-event tests pass against a disposable database.
4. Business owners approve the role matrix and missing workflow requirements.
5. GIS requirements are expressed as concrete test queries and benchmarked against candidate storage.
6. PR description, base-branch conflicts, and migration/rollback documentation are reconciled.

## 7. External technical reference

- PostGIS introduction and spatial capabilities: https://postgis.net/docs/postgis_introduction.html
- PostGIS spatial indexes and index-aware predicates: https://postgis.net/documentation/faq/spatial-indexes/

## Runtime findings and remediation — 2026-12-09

The first post-remediation compatibility matrix reached Bench initialization, MariaDB-backed site creation, app installation, and the real Frappe test runner on both matrix entries. The general CI workflow passed its Python/DocType validation, security/workflow contract tests, package assembly, type-check/build, and artifact upload steps.

The real Frappe test run then exposed two additional implementation defects:

- Customer users had no DocType-level read grant on Service Request. The record-level `has_permission` hook correctly restricted ownership, but Frappe denied all reads before the owner check could grant access. The DocType now grants Website User read only; the existing record-level hook and query condition continue to restrict customers to their own records. Website User has no write, create, or delete permission.
- The customer API inserted Audit Event directly with `ignore_permissions=True`, bypassing the intended trusted-write context helper. The API now calls `record_audit_event()`, which scopes and restores the internal audit-write flag.

Commits for these fixes:
- `d0e5f0fc8fe7bfe1f3c6a3483501e83fdf03073d` — use the trusted audit-event helper.
- `0ac102ae40a0126dbb0713ff698f9a6e5709831c` — grant Website User read-only DocType access so ownership hooks can decide each record.

**Validation status:** the new fixes are committed to the feature branch. The compatibility matrix must be rerun against the latest branch head before Frappe 15/16 support can be claimed. No merge, deployment, or EGID1 change is authorized or performed.
