# EGID0 Frappe Runtime Lock

This file records the exact application identity and framework references used by the disposable CI setup. Update all workflows and this file together when changing a dependency.

| Component | Locked identity | Notes |
|---|---|---|
| Frappe Framework | tag v16.63.0 | Bench initialization reference |
| ERPNext | tag v16.63.0 | Installed before EGID Core |
| Frappe CRM | tag v16.9.0, exact commit 77a694a4e0c6820781923654da9b48237ec53b96 | Frappe CRM release 16.9.0, commit dated 2026-12-15; each workflow asserts the checked-out HEAD before install |
| EGID application | package/app name egid_core, version 0.1.0 | frappe_app/setup.py, hooks.py and Python package must agree |
| Transaction database | MariaDB 11.8, `REPEATABLE-READ`. EGID sets `innodb_snapshot_isolation=OFF` for its own connections | Disposable CI database; not a production topology declaration. A server takes `deploy/mariadb/90-egid.cnf` with the same values |
| Cache and queue | Redis 7 | Separate disposable cache and queue services |
| Bench runtime | Python 3.14 in Frappe v16 setup workflow | Agent sidecar uses its own Python 3.11 runtime and is not a Frappe dependency |

## Installation order

1. Initialize Bench with Frappe v16.63.0.
2. Fetch and install ERPNext v16.63.0.
3. Fetch and install Frappe CRM at the pinned commit above.
4. Install EGID Core (egid_core) from the complete frappe_app package root.
5. Run migrations, application tests and browser acceptance.

All three setup paths — Frappe runtime validation, browser acceptance and Copilot setup — must use the same references and install order.

## Change control

- Frappe and ERPNext use exact v16.63.0 tags. CRM is fetched from version-16 only as a transport ref; every workflow must assert that apps/crm HEAD equals the locked SHA above before installation. A moved branch must fail CI until the lock is deliberately updated.
- When updating a lock, update all three workflows, the layout-contract test and this document in one change.
- A version change requires runtime, browser and static CI to pass on the same final commit.
- This lock does not authorize a production upgrade or deployment.
