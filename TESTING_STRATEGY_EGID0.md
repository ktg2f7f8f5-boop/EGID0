# EGID0 — Project-wide Testing Strategy

**Scope:** EGID0 repository and its isolated development branch only.
**Branch:** `codex/egid-core-frappe-mariadb`
**Protected boundary:** EGID1 is out of scope. Do not read, write, test against, deploy to, or migrate EGID1 as part of this strategy.

## Objective

Establish one repeatable test system for the complete EGID0 project. A green test in one layer must not be represented as proof that another layer passed.

## Test layers and required evidence

| Layer | Scope | Required checks | Current evidence |
|---|---|---|---|
| React / TypeScript UI | Visitor and authenticated UI, navigation, forms, state and accessibility contracts | `npm test`, `npm run build`, browser E2E at mobile/tablet/desktop breakpoints | Node contract tests and build are wired in existing CI; full browser E2E is not yet evidenced |
| Supabase data layer | SQL migrations, RLS, RPCs, storage policies and transactional behavior | Apply migrations to an isolated local Supabase/Postgres instance; run SQL/RLS integration tests with anonymous, customer A, customer B and admin identities | Existing acceptance criteria and static contract tests; full isolated database run is not yet evidenced |
| Frappe Core | DocTypes, hooks, lifecycle validation, roles, ownership and query scoping | Install app on disposable Frappe Bench + MariaDB; run `bench --site <test-site> run-tests --app egid_core` | Python syntax/DocType JSON checks are wired in CI; runtime Bench/MariaDB tests are not yet evidenced |
| Agent runtime | API contracts, permissions, audit, workflow and provider adapters | Python unit tests with mocked external providers; contract tests against EGID0 test fixtures | Dedicated runtime test execution needs to be confirmed and wired into CI |
| Cross-layer contracts | React-to-backend API contracts, identity propagation, status and lifecycle consistency | Contract tests using synthetic fixtures; verify denied access at the server boundary | Frappe API contract tests exist; end-to-end integration remains outstanding |
| Security / release | Authorization bypass, tenant isolation, secrets, uploads, audit and release controls | Negative security tests, dependency checks, secret scan, restore rehearsal and manual review | Security contract tests exist; independent penetration and restore evidence remain release gates |

## Required Frappe runtime test command

Run only against a disposable EGID0 test site with synthetic data:

```bash
bench --site egid0-test.local install-app egid_core
bench --site egid0-test.local run-tests --app egid_core
```

Do not point this command at production or any EGID1 environment.

## Minimum authorization matrix

For every customer-owned DocType and every exposed API, test these identities independently:

- Customer A: can list/read only records owned by A; cannot read, update or delete B's records.
- Customer B: symmetric isolation from A.
- Unauthenticated / Guest: cannot enumerate or read private records.
- EGID internal roles: access follows the explicit role matrix and assignment scope.
- System Manager: privileged access is explicit and separately audited.

Tests must cover both list/query filtering and direct document/API access. UI hiding is not a security control.

## Frappe tenant-isolation design gate

Do not add organization-level filters until the canonical relationship between User, Organization and membership is defined in EGID0. The current Organization DocType has organization profile fields but no membership child table or explicit user-membership relation. Until that model exists, mark organization-level isolation as **not implemented**, not passed.

## CI acceptance gates

A project-wide CI run is complete only when all applicable suites have reported separately:

1. Frontend unit/contract tests and production build.
2. Supabase migration + database/RLS integration tests on an isolated database.
3. Frappe DocType validation and live Bench/MariaDB integration tests.
4. Agent-runtime unit and contract tests.
5. Cross-layer API contract tests.
6. Security checks and artifact generation.

A skipped, unavailable, or unprovisioned suite must be reported as **NOT RUN**. Static syntax checks are not runtime tests. A successful build is not a security certification.

## Data and environment rules

- Use synthetic test users, organizations, requests, projects and audit records.
- Keep test credentials in CI secrets; never commit secrets or production data.
- Use disposable databases and reset them between integration suites.
- Do not connect test suites to production services.
- Do not modify EGID1, its repositories, databases, branches, credentials, or deployment targets.
- Do not merge or deploy from this work without a separate explicit release decision.

## Current status

This document defines the project-wide target and honest reporting standard. It does not claim that the complete suite has already run. The immediate next implementation step is to provision the disposable MariaDB/Frappe test job and then add isolated Supabase and agent-runtime jobs to EGID0 CI.
