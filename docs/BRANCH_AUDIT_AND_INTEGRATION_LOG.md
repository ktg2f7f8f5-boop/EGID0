# EGID0 Branch Audit & Integration Decision Log

Audit date: 2026-12-14 (UTC)
Repository: `ktg2f7f8f5-boop/EGID0`
Scope: branch inventory, recursive Git tree inspection, Frappe app structure, selected-branch CI evidence, and integration decision.

## 1. Decision

**Selected working integration branch: `EGID-UNIFIED-FRAPPE-CORE`**

This is a working integration baseline, not a release declaration. It was selected because it has the largest and most current modular Frappe app tree among the inspected branches, the broadest test footprint, and the most recent integrated lifecycle changes. It is not yet considered release-ready until the runtime validation is green and the remaining branch-specific features are reviewed for safe integration.

Current selected head before this audit fix:
- `1f1dd3ee8feb76c5955da4dd8d8f8ac5aad191de`

Audit fix commit:
- `be49ab3c74423266059b13c480753d420f239ae4`
- Change: add explicit System Manager access at permlevel 1 for EGID Brokerage Commission internal notes; remove duplicated permission rows while preserving EGID Finance Officer and EGID Owner access policy.
- CI for this fix was triggered:
  - Runtime: https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/49181914330
  - Static checks: https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/49181914276
  - Pages build: https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/49181913240
- **Verification status at document creation:** pending. Do not mark the fix passed until these runs complete successfully.

## 2. How the branches were assessed

All 85 branches returned by the repository branch inventory were enumerated. Their recursive Git trees were inspected for:
- total tracked files and `frappe_app/` files;
- Frappe modular API structure (`api/v1/`) versus legacy flat API (`egid_core/api.py`);
- test-file footprint;
- presence/absence of a Frappe app tree.

Existing GitHub Actions results were inspected for the strongest Frappe candidates. This was an evidence review of existing CI, not a claim that a new test suite was executed on all 85 branches.

## 3. Leading Frappe candidates

| Branch | Total files | Frappe app files | Test-path count | Structure | Existing CI evidence |
|---|---:|---:|---:|---|---|
| `EGID-UNIFIED-FRAPPE-CORE` | 455 | 171 | 18 | Modular `api/v1/`; no legacy flat API | Static checks passed and Pages build passed on head `1f1dd3e`; runtime installed app and ran migrations/tests, but 1 of 128 tests failed |
| `feat/customer-guide-nav-rc7-20261213` | 436 | 157 | 14 | Modular | Runtime and static checks passed on head `f1b5abf` |
| `feat/v16-rc7-content-parity-2026-12-13` | 427 | 153 | 14 | Modular | Runtime passed on head `6bce90d`; static checks failed |
| `feat/v4-content-catalog-reconciliation` | 415 | 144 | 14 | Modular | Runtime and static checks passed on head `a121322` |
| `fix/v16-opportunity-map-links-reference-2026-12-13` | 413 | 142 | 13 | Modular | Runtime and static checks passed on head `92dcc4d` |
| `fix/internal-ai-access-and-lifecycle-validation-2026-12-13` | 402 | 136 | 12 | Modular | Runtime and static checks passed on head `b49a94d` |
| `codex/egid-core-frappe-mariadb-main-sync` | 192 | 58 | 10 | Legacy flat API | Historical CI success; smaller and structurally older |
| `codex/egid-core-frappe-mariadb` | 182 | 52 | 10 | Legacy flat API | Historical CI success; smaller and structurally older |
| `codex/egid-core-preservation-reconcile` | 308 | 89 | 10 | Legacy flat API | Diverged/stale legacy structure; duplication and React/Supabase references |

The unified branch is 106 commits ahead of `feat/customer-guide-nav-rc7-20261213` (the comparison reports the latter as 106 commits behind and zero commits ahead). The latter has useful green CI evidence, but it is not a better integration base because it is materially behind the current modular core. It remains a source for selective feature comparison, not a replacement base.

## 4. Latest integrated-core validation evidence before the fix

For head `1f1dd3ee8feb76c5955da4dd8d8f8ac5aad191de`:
- Static checks: PASS — run 49181252146.
- Pages build/deployment: PASS — run 49181250746.
- Frappe v16 + MariaDB 11.8 runtime: FAIL — run 49181252224.
- Runtime setup, isolated database/Redis, Frappe v16 runtime, EGID app installation, and migrations all completed successfully.
- 128 tests ran; 127 passed and one failed:
  `test_internal_notes_are_scoped_to_responsible_roles`.
- Failure: `EGID Brokerage Commission.internal_notes` is permlevel 1, but the DocType lacked a permlevel-1 permission row for `System Manager`.
- The two EGID Expert Profile tests passed in that run.
- This was a field-level permission metadata failure, not an install or migration failure.

## 5. Fix recorded

Commit `be49ab3c74423266059b13c480753d420f239ae4` updates:
`frappe_app/egid_core/egid_brokerage/doctype/egid_brokerage_commission/egid_brokerage_commission.json`

The change explicitly grants `System Manager` read/write at permlevel 1, retains Finance Officer read/write at permlevel 1, and retains Owner read-only access at permlevel 1. Duplicate permission rows were removed. No payment gateway, payment collection, or payment channel was introduced; this is a permissions metadata correction only.

## 6. Branch inventory (85 branches)

The following branches were present in the inventory and tree-audited:

### Modular Frappe app trees
- `EGID-UNIFIED-FRAPPE-CORE`
- `chore/ast18-content-dedup`
- `docs/plot18-coordinate-provenance-audit`
- `docs/postgis-live-audit-map-integration-2026-12-13`
- `docs/v29-frappe-compatibility-matrix-2026-12-13`
- `feat/customer-guide-nav-rc7-20261213`
- `feat/customer-guided-assistant-navigation-2026-12-13`
- `feat/egid-versioned-finance-policies`
- `feat/frappe-portal-industrial-map`
- `feat/gis-ast18-reference-draft`
- `feat/plot18-internal-draft-registration`
- `feat/v4-content-catalog-reconciliation`
- `feat/v16-rc7-content-parity-2026-12-13`
- `fix/ast18-runtime-calibration`
- `fix/booking-gate1-tests-2026-12-12`
- `fix/frappe-default-zero-coordinates-2026-12-13`
- `fix/industrial-asset-empty-coordinate-defaults`
- `fix/internal-ai-access-and-lifecycle-validation-2026-12-13`
- `fix/map-and-form-usability-2026-12-13`
- `fix/map-and-form-usability-rebased-2026-12-13`
- `fix/opportunity-map-cad-details`
- `fix/payment-ledger-pglite-definer-2026-12-12`
- `fix/portal-map-resilience-and-style`
- `fix/pwa-cache-version-after-map-mobile-refresh-2026-12-13`
- `fix/v16-opportunity-map-links-reference-2026-12-13`

### Legacy Frappe app trees
- `codex/egid-core-frappe-mariadb`
- `codex/egid-core-frappe-mariadb-main-sync`
- `codex/egid-core-preservation-reconcile`
- `fix/frappe-permission-ci-2026-12-09`
- `fix/service-request-organization-routing-2026-12-10`
- `fix/service-request-organization-routing-v2`
- `fix/service-request-organization-routing-v3`
- `fix/service-request-organization-routing-v4`

### Other branches (no Frappe app tree at the audited head)
- `EGID-V3`
- `architecture/autonomous-agent-orchestrator`
- `architecture/egid0-structure-v2`
- `audit/initial-baseline`
- `audit/phase0-baseline-2026-12-06`
- `chore/egid0-manual-only-unconfigured-deploys`
- `codex/egid0-controlled-implementation`
- `codex/egid0-p0-hardening`
- `codex/egid0-v23-ui`
- `codex/egid0-v24-premium-dark-ui`
- `codex/egid0-v24-premium-ui-review`
- `continuation/2026-12-08`
- `crewai/egid0-agent-bootstrap`
- `delivery/verified-source-bundle`
- `docs/brokerage-operations-delivery-20261207`
- `docs/brokerage-workflow-readiness-20261207`
- `docs/egid0-current-readiness-audit-2026-12-03`
- `docs/egid0-database-audit-2026-12-06`
- `docs/egid0-live-readiness-2026-12-07`
- `docs/egid0-readiness-reconciliation-2026-12-03`
- `feat/admin-queue-filters`
- `feat/egid0-entry-gate`
- `feat/iphone-app-navigation`
- `feat/request-workflow-and-admin-guards`
- `feature/brokerage-admin-visibility-20261207`
- `feature/brokerage-case-assignment-20261207`
- `feature/brokerage-deal-commission-actions-20261207`
- `feature/brokerage-mandate-drafts-20261207`
- `feature/brokerage-viewing-offer-actions-20261207`
- `feature/full-platform-demo-fixtures-20261207`
- `feature/google-maps-links-project-factory-warehouse`
- `feature/guest-discovery-mode`
- `feature/ui-foundation-dark-light-dictionary-contact`
- `feature/ui-foundation-theme-i18n-contact-20261207`
- `fix/egid0-message-insert-approval-boundary`
- `fix/egid0-reply-rpc-regression-tests`
- `fix/egid0-vite-pages-deployment`
- `fix/egid0-white-screen-guard`
- `fix/guest-demo-data-fallback`
- `fix/official-reply-approval-gate`
- `fix/spatial-ref-rls-pages-build-2026-12-10`
- `hardening/egid0-agent-runtime`
- `ktg2f7f8f5-boop-patch-1`
- `main`
- `publish/brokerage-qualification-guard-20261207`
- `publish/egid0-preview-20261207`
- `rebuild/frontend-first`
- `revert-19-audit/initial-baseline`
- `security/auth-session-verification`
- `security/remediation-phase-1`
- `work/egid0-readiness-docs-2026-12-06`
- `work/no-vercel-github-pages`

## 7. Integration policy from this point

1. Keep `EGID-UNIFIED-FRAPPE-CORE` as the working integration baseline, subject to CI.
2. Do not merge a whole branch solely because it has a green historical run or more UI files.
3. Compare each useful source branch against the selected baseline, inspect its diff and dependencies, then port only non-duplicate compatible changes.
4. Prioritize the user's confirmed direction: native Frappe v16, no React rebuild, no v4 UI, GIS/PostGIS deferred, externally settled payments only, and private owner/finance payment evidence.
5. Every accepted integration must record source branch and SHA, target SHA, files/features changed, tests run, CI run URLs, conflicts/resolutions, and remaining risks.
6. Never mark a test, merge, deployment, or verification complete without a corresponding repository or CI record.

## 8. Next actions

- Wait for and record the CI result for commit `be49ab3c74423266059b13c480753d420f239ae4`.
- If runtime remains red, inspect the exact failing test and logs before any further change.
- Perform selective diff-based integration of the highest-value UI, navigation, map, finance-policy, brokerage, and hardening branches into the selected baseline. Keep PostGIS work deferred and do not invent AST-18 / plot 18 coordinates.
- Update this log after every completed integration and validation.


## 9. First selective integration after branch comparison

A source-branch diff review was performed before porting. No whole-branch merge was performed.

### Accepted change
- Source: `feat/v16-rc7-content-parity-2026-12-13`
- Source head: `6bce90daa572f53f3c95cc205b50d9ee15cd0a97`
- Source commit: `6bce90daa572f53f3c95cc205b50d9ee15cd0a97` (`fix(guide): localize suggested search queries with portal language`)
- Target: `EGID-UNIFIED-FRAPPE-CORE`
- Target commit: `b5ec9a0576cccf807c43b8e4421b22c2836f7a1d`
- File: `frappe_app/egid_core/public/js/egid-portal-rc7-catalog.js`
- Change: when the portal language changes, update both the visible suggestion label and its `data-guide-query` value. Previously only the label changed, so selecting an English-labeled suggestion could still submit the Arabic search phrase.
- Scope: one-file functional correction; no React, no new data model, no permission change.
- Validation: CI for the target commit must be checked before calling this integration verified.

### Reviewed but not merged wholesale
- `feat/egid-versioned-finance-policies`: its finance-policy DocType, controller, API and test content are already present in the selected branch with matching file blob hashes; no duplicate merge required.
- `feat/frappe-portal-industrial-map`: its portal HTML is an older variant. The selected branch already contains the map, verified/public-only data filtering, map tile error handling, RTL/dark-mode behavior, and additional paid/remaining/payment-status fields. The older file was not copied over the newer portal.
- `feat/plot18-internal-draft-registration` and `feat/gis-ast18-reference-draft`: useful CAD calibration and draft-import reference material was reviewed. The selected branch already has the draft-import runbook and newer asset/API implementations. No draft import was executed, no coordinates were promoted to verified status, and no GIS/PostGIS dependency was activated.
- `docs/v29-frappe-compatibility-matrix-2026-12-13`: the compatibility assessment is useful as a reference and should be incorporated into the long-term documentation set after a final content/path review; no product code was copied from this branch.

### Merge discipline
The above outcomes distinguish a real selective port from a branch merge. Source branches remain intact. Future ports must use the same file-level review and be recorded here with source and target SHAs.
