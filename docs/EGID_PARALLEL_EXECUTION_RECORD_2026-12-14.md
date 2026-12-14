# EGID Parallel Execution Record — 14 December 2026

**Repository:** `ktg2f7f8f5-boop/EGID0`  
**Canonical working branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Verified branch head:** `9357c4078e9750f1394f41c74ffe47ed853ad6f6`  
**Merged change:** PR #92 — `feat(frappe): complete EGID client registration lifecycle`  
**Merge commit:** `9357c4078e9750f1394f41c74ffe47ed853ad6f6`

## 1. Fixed execution baseline

All implementation, integration and verification work remains inside EGID0 on `EGID-UNIFIED-FRAPPE-CORE`. Do not switch to `main`, EGID1, EGID-V3, or a feature branch as the execution base. Source branches are read-only comparison inputs; port only reviewed, non-duplicate changes.

PR #92 was merged into the canonical branch at 2026-12-14 00:16:40 UTC. It completed the EGID-native client onboarding lifecycle in place. Its scope includes private one-time status tracking, hashed tokens, guest rate limits, independent email/phone duplicate checks, human verification, least-privilege EGID Client role assignment, restricted Desk review actions, suspend/reinstate controls, and field/workflow edit protection.

## 2. Parallel verification evidence on the merged head

Both required GitHub Actions workflows completed successfully against the exact merged head `9357c4078e9750f1394f41c74ffe47ed853ad6f6`:

| Workflow | Run | Result |
|---|---:|---|
| EGID Unified Core static checks | [#1434](https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/49183928897) | PASS |
| EGID Frappe v16 runtime validation | [#780](https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/49183928971) | PASS |

### Static checks

- Python source compilation: passed.
- Agent Runtime unit and recovery tests: passed.
- Frappe assistant endpoint behavior tests: passed.
- Frappe DocType JSON validation: passed.
- Frontend adapter syntax checks: passed.
- EGID UI smoke suite: **289 passed, 0 failed**.
- Vite preview production build: passed.

### Frappe v16 + MariaDB runtime

The workflow installed EGID Core and Frappe CRM in a disposable Bench, ran migrations and after-migrate hooks, enabled tests, ran app tests and post-install smoke verification.

- EGID Core: **135 tests passed**.
- Additional EGID integration suite: **8 tests passed**.
- Frappe CRM suite: **780 tests passed; 11 skipped by the upstream suite**.
- Additional CRM suite: **312 tests passed**.
- Additional CRM suite: **5 tests passed**.
- Post-install smoke: **passed** on Frappe **16.65.0**, database available.
- Installed/verified domain DocTypes include Industrial Asset, Asset Inquiry, Brokerage Case, Brokerage Mandate, Brokerage Viewing, Brokerage Offer, Brokerage Deal, Brokerage Commission and Brokerage Payment Receipt.
- AST-18 remains a private draft: Pending Review / Unpublished; CAD units Unknown; calibration Evidence Required; boundary review Not Submitted.

The successful runtime job proves installation, migration and the listed tests on a disposable CI site. It does not prove production hosting, live customer-data migration, or browser acceptance on a deployed Frappe site.

## 3. Branch and source inspection

- The branch inventory returned 87 EGID0 branches. The modular Frappe integration branch is retained as the only working baseline.
- Comparison with `main` shows the canonical Frappe branch is substantially ahead and has diverged; `main` is not the target for this execution.
- PR #91 is a documentation-only EGID3 reuse audit and remains a draft. Its head is 30 commits behind the canonical branch and adds only the audit document; do not merge it wholesale.
- EGID3 remains a read-only source. Its app, DocTypes, roles, APIs and portal mounting differ from EGID0. Do not copy the EGID3 app over `egid_core`.
- Keep the existing EGID0 Frappe v16 portal and Desk. No React rebuild, no V4/UV4 replacement, no EGID1 changes.
- GIS/PostGIS and external hosting/domain setup remain deferred and must not block core work.

## 4. Next work — migration, tests and inspection

Continue the three workstreams in parallel on the fixed branch:

1. **Migration and functional completion:** reconcile canonical EGID business requirements against existing EGID0 DocTypes and native Frappe/CRM/ERPNext capabilities. Prioritize the industrial brokerage lifecycle and organization/client ownership, then service requests, projects, experts and consultation scheduling. Avoid duplicate DocTypes and duplicate ledgers.
2. **Testing:** expand real MariaDB tests for organization/tenant isolation, role and field-level permissions, invalid workflow transitions, idempotency, transaction rollback, brokerage mandate/viewing/offer/deal/commission lifecycle, and finance approval boundaries.
3. **Inspection and selective reuse:** compare remaining source branches and EGID3 candidates file-by-file against this exact baseline. Record source SHA, target SHA, decision, conflicts, tests and evidence for each accepted port. Do not merge whole branches based on historical green CI.

## 5. Non-negotiable release boundaries

- No production database migration or cutover is authorized by these CI results.
- No live deployment is claimed or performed by PR #92.
- Payment collection remains outside the platform. The system may record payment evidence/status and outstanding amounts under owner/finance authorization; it must not introduce payment gateways or collection channels.
- Sensitive payment evidence and financial details remain restricted to the owner and Finance, with owner approval required for financial review/confirmation.
- No GIS/PostGIS activation, no fabricated Plot 18 geometry, and no publication of unverified assets.
- A module is not complete until its data model, ownership, server permissions, workflow, runtime tests, user journey, audit evidence and operational controls are all proven.

## 6. Evidence references

- PR #92: https://github.com/ktg2f7f8f5-boop/EGID0/pull/92
- Static checks #1434: https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/49183928897
- Frappe runtime #780: https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/49183928971
- EGID3 reuse audit: `docs/EGID3_FRAPPE_REUSE_AUDIT_2026-12-14.md`
- Migration inventory: `docs/EGID_MIGRATION_PLAN_AND_INVENTORY_2026-12-12.md`
- Branch audit: `docs/BRANCH_AUDIT_AND_INTEGRATION_LOG.md`
