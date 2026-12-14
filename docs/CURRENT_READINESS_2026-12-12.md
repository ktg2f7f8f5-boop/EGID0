# EGID0 Current Readiness — 12 December 2026

**Scope:** EGID0 only  
**Working branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Verified source commit:** `0742d59005abe6148b9b7b7fe02c4715c80aa3a4`  
**Latest verified workflow:** EGID Unified Core static checks #652  
**Workflow run:** https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/48991561474

## 1. Verified result

Run #652 completed successfully on the source commit above.

- Node contract/UI suite: **204 passed, 0 failed**.
- Agent Runtime unit and recovery suite: **85 passed**.
- Frappe assistant endpoint behavior suite: **10 passed**.
- Python source compilation: passed.
- Frappe DocType JSON validation: passed.
- Frontend adapter syntax checks: passed.
- EGID UI smoke tests: passed.
- Vite production preview build: passed.

The Vite build emitted non-fatal warnings that three legacy scripts in `index.html` are not bundled because they are classic scripts without `type="module"`. Do not convert them to modules without checking script execution order and the legacy preview behavior.

## 2. Changes included in the verified source

- Stabilized booking integration-test fixtures and the unauthenticated RPC guard test.
- Completed the missing EGID Core module scaffold README.
- Preserved the Frappe v16 target app structure and existing API contracts.
- No production database migration or cutover was performed.

## 3. Actual implementation boundary

The Frappe application currently contains a first vertical slice:

- EGID Industrial Asset DocType and server-side validation.
- EGID Asset Inquiry DocType and authenticated inquiry submission.
- Verified/publication review gates and role-restricted queues.
- Public catalogue projection limited to verified and published assets.
- Frappe context and health endpoints.
- Internal EGID AI Operations Desk page and authenticated bridge to the separate Agent Runtime.

The ten module directories are architectural scaffolding unless a module's DocTypes, controllers, permissions, workflows, tests and UI are explicitly present. Their existence does not mean the modules are complete.

## 4. Runtime and data ownership — important

The passing static workflow #673 remains **static, contract and frontend-build validation**. A separate disposable Frappe v16 runtime workflow has now progressed beyond image startup and application installation in earlier attempts, but its full runtime gate is **not yet passed**.

Runtime investigation established:

- MariaDB 11.8 and Redis start successfully, and the official `frappe/erpnext:v16.63.0` image starts successfully.
- `bench new-site` installed the EGID app and `bench migrate` completed successfully in an earlier attempt.
- The test site initially had `allow_tests` disabled; the workflow now enables it explicitly.
- Runtime checks exposed an incorrect app package staging root and misplaced test package. The workflow now stages the Frappe Python package under `apps/egid_core/egid_core`, and the tests/smoke module now live under `frappe_app/egid_core/tests`.
- The latest runtime attempt (#19) was cancelled before the install/test step completed; it does not establish a pass. The corrected package layout still requires a fresh uninterrupted runtime run.

As of this readiness record:
- No live Frappe API endpoint or authenticated reverse-proxy connection has been verified.
- GitHub Pages is a static preview and cannot execute authenticated Frappe session/CSRF workflows.
- The current React preview continues to use Supabase as its authoritative writer for the domains documented in `docs/EGID_DATA_OWNERSHIP_AND_INTEGRATION_CONTRACT_2026-12-12.md`.
- Frappe's industrial asset implementation remains an isolated target prototype. Do not dual-write or cut over any domain without an approved migration, reconciliation, permission, rollback and acceptance plan.
- The Agent Runtime remains separate and stores agent/task/supervision metadata, not canonical customer, asset, deal or financial records.

## 5. Next release gates

These are the remaining engineering gates, in order:

1. **Frappe v16 runtime gate:** rerun the corrected package layout in a disposable Frappe v16 Bench and MariaDB site; confirm `install-app`, `migrate`, `allow_tests`, the Frappe test runner and the post-install smoke check all pass.
2. **Permission gate:** exercise guest, customer, verification officer, brokerage officer, auditor and system manager identities, including negative cross-customer and cross-role access.
3. **Portal/Desk gate:** browser E2E tests for Arabic/English, RTL/LTR, mobile layout, customer portal and staff Desk.
4. **Business lifecycle gate:** implement and test the remaining CRM, brokerage, service, project, finance and compliance domains; do not call a module complete based on its scaffold.
5. **Financial gate:** server-side payment verification, immutable commission calculation snapshots, approval separation, settlement and audit evidence.
6. **Data migration gate:** inventory current Supabase schemas and writers, map stable IDs, rehearse migration, reconcile counts/checksums, test rollback, then switch one domain at a time. No dual-write.
7. **Storage/operations gate:** private document/audio access, retention, backup/restore, monitoring and operational runbooks.
8. **Security gate:** recheck current Supabase Security Advisor findings, resolve owner-controlled PostGIS findings through a supported admin path, and repeat role/RLS regression tests.
9. **Release gate:** rerun all CI, independent security review and product acceptance. No merge to `main` or production activation before approval.

## 6. Protected boundaries

- EGID1 remains untouched.
- `main` remains untouched by this work.
- No live Supabase schema/data changes were made.
- GIS/PostGIS and external domain/hosting work remain non-blocking for core development, but any outstanding security finding remains a production-release blocker.
- No secrets, customer data or service credentials belong in repository files or browser code.

## 7. Resume point

Resume from branch `EGID-UNIFIED-FRAPPE-CORE`, latest working commit `72d6afbc21baf549a96559ce9f67cfb658281449`. Static/build validation #673 passed. The next proof is an uninterrupted Frappe v16 + MariaDB runtime run against the corrected package root and test location; do not label the app production-ready before that gate passes.
