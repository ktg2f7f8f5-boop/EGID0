# EGID — Reconciliation and Preservation Status

**Snapshot:** 2026-12-12  
**Scope:** EGID0 reconciliation only. EGID1 is protected and untouched.

## 1. Authoritative architecture
`docs/ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md` is the accepted target:
- Frappe Framework v16 is the primary application and business-logic shell.
- Frappe Desk serves EGID staff; Frappe Web Portal is the default client/expert surface.
- React is reserved for approved specialist experiences, not a duplicate administration or business-rules layer.
- MariaDB/DocTypes become the transactional source of truth after per-domain migration and acceptance.
- Supabase remains the current writer for existing preview domains until each domain has a controlled cutover. No dual writes.
- ERPNext v16 is an optional integrated finance/procurement layer after mapping and acceptance.
- v29/RC6 HTML/ZIP are frozen feature references, not production templates.

## 2. Repository checkpoints
| Reference | Current HEAD | State |
|---|---|---|
| EGID0 `main` | `52b8afbeb01711e15a1de67a45a93a1015264e17` | PR #65 merged; read-only for this reconciliation |
| Original `EGID-UNIFIED-FRAPPE-CORE` | `ffaeb360787228b9e070aedd45ec6d16f60e819e` | Preserved source branch; do not overwrite |
| PR #63 foundation | `ce2bb8c1decd6963333f828e06d85aded59a21af` | Draft, not merged |
| PR #66 reconciliation | `bb6ac0d4d313eac43f6b607633c9951d49e4edf8` | Draft, not merged |

Latest tree comparison: original branch has 55 files not present in PR #66; PR #66 has 66 files not present in the original; 39 shared paths have different contents. The original branch is not a duplicate of PR #63 or PR #66.

The ten Frappe module scaffolds and `modules.txt` have now been restored into PR #66. The remaining original-only Frappe source includes the legacy asset/inquiry DocTypes, versioned API endpoints, internal AI Operations Desk page, requirements file and tests. These are held for controlled integration, not discarded.

## 3. Verified validation on PR #66 head `bb6ac0d`
- Node test suite: **101/101 passed**.
- TypeScript/Vite build and delivery packaging: passed.
- Security/workflow contract tests: passed.
- Agent Runtime CI: passed.
- CodeQL Advanced: passed.
- Datadog workflow: passed; live synthetics remain conditional on configured credentials.
- Frappe 15 / MariaDB 10.11: **64 integration tests passed**.
- Frappe 16.65.0 / MariaDB 11.8: **64 integration tests passed**.

These results validate the isolated PR #66 source and disposable test environments. They do not establish production readiness, data cutover, full module completion, or browser acceptance.

## 4. Work preserved in PR #66
- Accepted architecture, readiness, security, data-ownership, migration and AI-governance documentation.
- Nine December 12 Supabase migrations as source files only; none were executed against a live database.
- PGlite-backed brokerage, booking, lifecycle, role-scope and RPC tests.
- Additional Agent Runtime supervisor, delegation, registry, worker, backup and restore-drill code/tests.
- Six Frappe frontend adapters and the ten-domain module scaffold.
- React workflow features restored without replacing the newer main shell:
  - structured brokerage qualification;
  - industrial-property technical/legal fields;
  - project-linked service requests and five-option responsibility selection;
  - broker/supervisor assignment with separation of duties;
  - atomic consultation booking;
  - server-authoritative commission status and payment RPCs.
- Security contract tests now assert server-side RPC enforcement rather than weaker client-side table updates.

## 5. Frappe source still to integrate
1. Add and test the original `EGID Industrial Asset` and `EGID Asset Inquiry` DocTypes alongside the 12-DocType foundation.
2. Resolve `EGID Industrial Asset` versus `Industrial Property` as one canonical asset model. Preserve asset inquiry separately from general service requests.
3. Reconcile the old `api/v1` package with the current `api.py` implementation without breaking existing API paths.
4. Merge the original roles and Desk page configuration with current server-side tenant permissions.
5. Activate only the internal AI Operations API/page. Do not enable the legacy customer-facing assistant endpoint; AI remains advisory and human-approved.
6. Convert the v29/RC6 seven workflows and service catalog into Frappe DocTypes, Workflows, roles and accepted Portal/Desk surfaces.
7. Implement the project-level responsibility child table; the restored React request fields are not yet a complete Frappe project matrix.

## 6. EGID-V3 and preview state
- EGID-V3 contains seven PWA-related files absent from current main: four icon assets, a service worker, a headers template and publishing documentation; its `index.html` and `manifest.webmanifest` also differ.
- The current main Pages workflow builds Vite `dist/` and is manual-only (`workflow_dispatch`). Automatic deployment was deliberately stopped by commit `0c50e3f`.
- Latest successful Pages run 48855763164 deployed `0c50e3f` at 2026-12-11 19:13 UTC. PR #65 merged at 19:20 UTC as `52b8af`; therefore the public preview is stale and does not contain the EGID-V3 merge. PR #66 is also not deployed.
- No manual deployment was triggered. The legacy service worker and `_headers` template are not to be activated as-is.

## 7. Remaining release gates
- Complete the Frappe DocType/API/role reconciliation and add domain workflows.
- Reconcile current Supabase schema history with the nine restored migration sources; do not replay live migrations.
- Complete authenticated browser acceptance in Arabic/English RTL/LTR, iPhone safe areas, tablet, desktop and landscape.
- Verify every critical click path and role boundary.
- Obtain explicit owner approval before any merge, manual Pages dispatch, production deployment or data cutover.

## 8. Out-of-scope side effect to disclose
A separate EGID3 branch `codex/egid3-phase3-foundation` was modified during a Frappe v16/ERPNext compatibility check. Its disposable integration workflow passed after adding two missing DocType controllers and starting Bench Redis services. The repository's existing Pages workflow also automatically published that branch's preview. No EGID1 or production database was changed. Further EGID3 changes are stopped pending explicit authorization.
