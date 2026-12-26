# EGID Core — Frappe v16 runtime acceptance

This app is maintained in the current modular layout under `frappe_app/egid_core/`.
Run runtime tests only on a disposable Frappe v16 Bench site backed by MariaDB. The CI dependency lock is recorded in docs/frappe-runtime-lock.md.
Do not point these commands at production or at a site containing real customer data.

## Install and dependency order

The repository runtime workflow provisions an isolated Frappe v16 + MariaDB environment,
installs ERPNext, then Frappe CRM, and installs EGID Core last. Keep this dependency order
consistent with `.github/workflows/frappe-v16-runtime-checks.yml`.

## Runtime acceptance commands

From the Bench directory, on the disposable site:

```bash
bench --site <disposable-site> migrate
bench --site <disposable-site> run-tests --app egid_core
bench --site <disposable-site> run-tests --app crm
bench --site <disposable-site> execute egid_core.tests.smoke.verify_installation
```

## Required EGID checks

- Frappe Framework and ERPNext are pinned to v16.63.0; Frappe CRM is pinned to commit 77a694a4e0c6820781923654da9b48237ec53b96 (16.9.0).
- MariaDB 11.8 and Redis 7 are the isolated CI services; static compilation alone is not runtime acceptance.
- ERPNext, CRM and EGID Core are installed on the same disposable site.
- EGID migrations complete and the smoke check confirms the expected DocTypes and restricted review page.
- Customer-owned records are scoped server-side; direct document reads and writes must enforce ownership and role permissions.
- Public catalogue output includes only approved/published records and an explicit safe field projection.
- Brokerage actions, finance evidence, review and confirmation are separated by server-side role checks.
- Payment and collection remain outside EGID: the system records submitted evidence or a payment statement and displays paid, outstanding and remaining amounts; it does not expose payment channels or collect funds.
- AST-18 remains an internal unverified reference until authoritative survey evidence and human review exist. Missing coordinates must never be replaced with invented or zero coordinates.
- Guest access cannot create customer records or access private customer, finance, audit or operations data.
- Customer-facing official replies and sensitive approvals remain subject to authorized human review.

## Evidence and reporting

A test is passed only when its GitHub Actions run or disposable-site output is successful
for the exact commit SHA being assessed. Record the workflow URL, commit SHA, Frappe version,
MariaDB version and failing test details. A successful repository build is not proof of
live authentication, production deployment or complete EGID workflow acceptance.

The canonical automated runtime workflow is
`.github/workflows/frappe-v16-runtime-checks.yml`.
