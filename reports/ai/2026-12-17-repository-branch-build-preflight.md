# EGID0 Repository, Branch and Build Preflight — 2026-12-17

## Scope and authority

- Primary product repository: ktg2f7f8f5-boop/EGID0.
- Canonical application branch: EGID-UNIFIED-FRAPPE-CORE (protected).
- Current authorized cleanup branch: chore/frappe-only-repository-cleanup, PR #104.
- Separate private test repository inspected read-only: ktg2f7f8f5-boop/Frappe-EGID-TEST. It is not the canonical EGID0 source.
- EGID1 and EGID3 were not inspected or modified. The EGID0 main branch was not modified.
- No merge, deployment, branch deletion, branch-protection change or production data operation was performed.

## Current repository state

| Repository branch | Head SHA | Protection | Files | Verified stack state |
|---|---|---|---:|---|
| EGID-UNIFIED-FRAPPE-CORE | e18bd720fc47 | Protected | 488 | Still mixed; React/Supabase artifacts remain until PR #104 is approved and merged |
| main | 7da2d548c6dd | Unprotected | 475 | Mixed legacy stack; intentionally untouched |
| chore/frappe-only-repository-cleanup | 68d4d35d6d97 | Unprotected | 371 | Frappe-only tree; Cairo assets packaged in-app; no legacy root preview assets |
| archive/react-supabase-original | 04a679859107 | Unprotected | 253 | Preserved React/Vite/Supabase snapshot; no Frappe app package |

Only the cleanup branch is currently verified as Frappe-only. A clean feature branch does not automatically clean the canonical branch or the other historical branches.

## Recursive branch inventory — all 95 branches

Classification is based on recursive tree-path inspection at the time of this report. “Mixed” means Frappe and legacy application artifacts coexist; “Legacy non-Frappe” means no Frappe app package was found in that branch. The archive branch and bundle-only snapshot are listed separately.

| Branch | Classification | Head SHA (short) | Protection |
|---|---|---|---|
| EGID-UNIFIED-FRAPPE-CORE | Mixed: Frappe + legacy stack | e18bd720 | protected |
| EGID-V3 | Legacy non-Frappe | 92c10cda | unprotected |
| architecture/autonomous-agent-orchestrator | Legacy non-Frappe | ad60aa67 | unprotected |
| architecture/egid0-structure-v2 | Legacy non-Frappe | 8035de95 | unprotected |
| archive/react-supabase-original | Dedicated React/Supabase archive | 04a67985 | unprotected |
| audit/admin-probe-20261215 | Mixed: Frappe + legacy stack | ce2f05f2 | unprotected |
| audit/initial-baseline | Legacy non-Frappe | 3970cbc2 | unprotected |
| audit/phase0-baseline-2026-12-06 | Legacy non-Frappe | dc039baa | unprotected |
| chore/ast18-content-dedup | Mixed: Frappe + legacy stack | dd1b39f1 | unprotected |
| chore/egid0-manual-only-unconfigured-deploys | Legacy non-Frappe | 60f425db | unprotected |
| chore/frappe-only-repository-cleanup | Frappe-only working branch | 68d4d35d6d97 | unprotected |
| codex/egid0-controlled-implementation | Legacy non-Frappe | d9220522 | unprotected |
| codex/egid0-egid3-frappe-reuse-audit-20261214 | Mixed: Frappe + legacy stack | fe028b78 | unprotected |
| codex/egid0-frappe-client-registration-complete-20261214 | Mixed: Frappe + legacy stack | 1a238801 | unprotected |
| codex/egid0-p0-hardening | Legacy non-Frappe | d3c72ae7 | unprotected |
| codex/egid0-v23-ui | Legacy non-Frappe | 945ddf23 | unprotected |
| codex/egid0-v24-premium-dark-ui | Legacy non-Frappe | 33d9714b | unprotected |
| codex/egid0-v24-premium-ui-review | Legacy non-Frappe | 92523674 | unprotected |
| codex/egid-core-frappe-mariadb | Mixed: Frappe + legacy stack | 0909b895 | unprotected |
| codex/egid-core-frappe-mariadb-main-sync | Mixed: Frappe + legacy stack | ce2bb8c1 | unprotected |
| codex/egid-core-preservation-reconcile | Mixed: Frappe + legacy stack | 6f102833 | unprotected |
| continuation/2026-12-08 | Legacy non-Frappe | e7921d8c | unprotected |
| crewai/egid0-agent-bootstrap | Legacy non-Frappe | 7e8ca8a7 | unprotected |
| delivery/verified-source-bundle | Legacy non-Frappe | 19a3ed72 | unprotected |
| docs/brokerage-operations-delivery-20261207 | Legacy non-Frappe | b4f4c4f4 | unprotected |
| docs/brokerage-workflow-readiness-20261207 | Legacy non-Frappe | 8f6761b7 | unprotected |
| docs/egid0-current-readiness-audit-2026-12-03 | Legacy non-Frappe | 281a9d40 | unprotected |
| docs/egid0-database-audit-2026-12-06 | Legacy non-Frappe | 0763bbdc | unprotected |
| docs/egid0-live-readiness-2026-12-07 | Legacy non-Frappe | 33b0758f | unprotected |
| docs/egid0-readiness-reconciliation-2026-12-03 | Legacy non-Frappe | 2d6da480 | unprotected |
| docs/egid-weekly-proposals-2026-12-15 | Mixed: Frappe + legacy stack | 4879e309 | unprotected |
| docs/plot18-coordinate-provenance-audit | Mixed: Frappe + legacy stack | c15cf244 | unprotected |
| docs/postgis-live-audit-map-integration-2026-12-13 | Mixed: Frappe + legacy stack | 1ecc18c1 | unprotected |
| docs/v29-frappe-compatibility-matrix-2026-12-13 | Mixed: Frappe + legacy stack | bcb41c5e | unprotected |
| feat/admin-queue-filters | Legacy non-Frappe | 524d4f4d | unprotected |
| feat/customer-guide-nav-rc7-20261213 | Mixed: Frappe + legacy stack | f1b5abf2 | unprotected |
| feat/customer-guided-assistant-navigation-2026-12-13 | Mixed: Frappe + legacy stack | 6b729c9b | unprotected |
| feat/egid0-entry-gate | Legacy non-Frappe | 3701f579 | unprotected |
| feat/egid-versioned-finance-policies | Mixed: Frappe + legacy stack | 3f6ef168 | unprotected |
| feat/frappe-portal-industrial-map | Mixed: Frappe + legacy stack | 9a7adf84 | unprotected |
| feat/gis-ast18-reference-draft | Mixed: Frappe + legacy stack | c81c70af | unprotected |
| feat/iphone-app-navigation | Legacy non-Frappe | f20e5f1c | unprotected |
| feat/plot18-internal-draft-registration | Mixed: Frappe + legacy stack | d3a5d761 | unprotected |
| feat/request-workflow-and-admin-guards | Legacy non-Frappe | 557701ff | unprotected |
| feat/v4-content-catalog-reconciliation | Mixed: Frappe + legacy stack | a1213222 | unprotected |
| feat/v16-rc7-content-parity-2026-12-13 | Mixed: Frappe + legacy stack | 6bce90da | unprotected |
| feature/brokerage-admin-visibility-20261207 | Legacy non-Frappe | c2c0971c | unprotected |
| feature/brokerage-case-assignment-20261207 | Legacy non-Frappe | aad30c46 | unprotected |
| feature/brokerage-deal-commission-actions-20261207 | Legacy non-Frappe | f146a3dc | unprotected |
| feature/brokerage-mandate-drafts-20261207 | Legacy non-Frappe | b001fc83 | unprotected |
| feature/brokerage-viewing-offer-actions-20261207 | Legacy non-Frappe | 3341d17c | unprotected |
| feature/full-platform-demo-fixtures-20261207 | Legacy non-Frappe | 4151dac2 | unprotected |
| feature/google-maps-links-project-factory-warehouse | Legacy non-Frappe | f2a44bcf | unprotected |
| feature/guest-discovery-mode | Legacy non-Frappe | c6539e8c | unprotected |
| feature/ui-foundation-dark-light-dictionary-contact | Legacy non-Frappe | bee1de68 | unprotected |
| feature/ui-foundation-theme-i18n-contact-20261207 | Legacy non-Frappe | 5fa30bd7 | unprotected |
| fix/assistant-test-module-stub-order-20261215 | Mixed: Frappe + legacy stack | e1817013 | unprotected |
| fix/ast18-runtime-calibration | Mixed: Frappe + legacy stack | 4940a42c | unprotected |
| fix/booking-gate1-tests-2026-12-12 | Mixed: Frappe + legacy stack | 657290ee | unprotected |
| fix/egid0-message-insert-approval-boundary | Legacy non-Frappe | b7694737 | unprotected |
| fix/egid0-reply-rpc-regression-tests | Legacy non-Frappe | 8001a94f | unprotected |
| fix/egid0-vite-pages-deployment | Legacy non-Frappe | 655dcca9 | unprotected |
| fix/egid0-white-screen-guard | Legacy non-Frappe | 1f62bf19 | unprotected |
| fix/egid-ci-permissions-codeowners | Mixed: Frappe + legacy stack | d5e6e8da | unprotected |
| fix/frappe-default-zero-coordinates-2026-12-13 | Mixed: Frappe + legacy stack | 3bf76669 | unprotected |
| fix/frappe-permission-ci-2026-12-09 | Mixed: Frappe + legacy stack | 18e8a237 | unprotected |
| fix/frappe-permission-hook-fallbacks-20261215 | Mixed: Frappe + legacy stack | 6a7a0a90 | unprotected |
| fix/frappe-v16-ci-security-20261216 | Mixed: Frappe + legacy stack | 39dfe760 | unprotected |
| fix/guest-demo-data-fallback | Legacy non-Frappe | 67045dd4 | unprotected |
| fix/industrial-asset-empty-coordinate-defaults | Mixed: Frappe + legacy stack | 5846f6db | unprotected |
| fix/internal-ai-access-and-lifecycle-validation-2026-12-13 | Mixed: Frappe + legacy stack | b49a94db | unprotected |
| fix/map-and-form-usability-2026-12-13 | Mixed: Frappe + legacy stack | 5bc16b71 | unprotected |
| fix/map-and-form-usability-rebased-2026-12-13 | Mixed: Frappe + legacy stack | 2f47e933 | unprotected |
| fix/official-reply-approval-gate | Legacy non-Frappe | 03419e6a | unprotected |
| fix/opportunity-map-cad-details | Mixed: Frappe + legacy stack | e61b630b | unprotected |
| fix/payment-ledger-pglite-definer-2026-12-12 | Mixed: Frappe + legacy stack | 673ab903 | unprotected |
| fix/portal-map-resilience-and-style | Mixed: Frappe + legacy stack | 9f93a3a3 | unprotected |
| fix/pwa-cache-version-after-map-mobile-refresh-2026-12-13 | Mixed: Frappe + legacy stack | 057c2734 | unprotected |
| fix/service-request-organization-routing-2026-12-10 | Mixed: Frappe + legacy stack | 25530e36 | unprotected |
| fix/service-request-organization-routing-v2 | Mixed: Frappe + legacy stack | 87328554 | unprotected |
| fix/service-request-organization-routing-v3 | Mixed: Frappe + legacy stack | 11089341 | unprotected |
| fix/service-request-organization-routing-v4 | Mixed: Frappe + legacy stack | 36fe9c13 | unprotected |
| fix/spatial-ref-rls-pages-build-2026-12-10 | Legacy non-Frappe | 9e9930ff | unprotected |
| fix/v16-opportunity-map-links-reference-2026-12-13 | Mixed: Frappe + legacy stack | 92dcc4de | unprotected |
| hardening/egid0-agent-runtime | Legacy non-Frappe | aed8b11f | unprotected |
| ktg2f7f8f5-boop-patch-1 | Legacy bundle snapshot | 0eb3da22 | unprotected |
| main | Mixed: Frappe + legacy stack | 7da2d548 | unprotected |
| publish/brokerage-qualification-guard-20261207 | Legacy non-Frappe | 68076f08 | unprotected |
| publish/egid0-preview-20261207 | Legacy non-Frappe | 46364cde | unprotected |
| rebuild/frontend-first | Legacy non-Frappe | 391d340e | unprotected |
| revert-19-audit/initial-baseline | Legacy non-Frappe | e688b61e | unprotected |
| security/auth-session-verification | Legacy non-Frappe | e293cdb9 | unprotected |
| security/remediation-phase-1 | Legacy non-Frappe | f97028e3 | unprotected |
| work/egid0-readiness-docs-2026-12-06 | Legacy non-Frappe | f02265cb | unprotected |
| work/no-vercel-github-pages | Legacy non-Frappe | 5dcd87db | unprotected |

### Counts

- Frappe-only working branch: 1
- Mixed Frappe + legacy branches: 42
- Legacy non-Frappe branches: 50
- Dedicated React/Supabase archive branch: 1
- Legacy bundle snapshot: 1
- Total: 95

## Open pull requests targeting the canonical Frappe branch

| PR | Source branch | State | Required handling |
|---|---|---|---|
| #104 | chore/frappe-only-repository-cleanup | Draft | Frappe cleanup candidate |
| #103 | fix/egid-ci-permissions-codeowners | Draft | Must be rebased and re-audited before merge |
| #102 | fix/frappe-permission-hook-fallbacks-20261215 | Draft | Must be rebased and re-audited before merge |
| #101 | fix/assistant-test-module-stub-order-20261215 | Draft | Must be rebased and re-audited before merge |
| #100 | audit/admin-probe-20261215 | Draft | Must be rebased and re-audited before merge |
| #96 | docs/egid-weekly-proposals-2026-12-15 | Draft | Must be rebased and re-audited before merge |
| #91 | codex/egid0-egid3-frappe-reuse-audit-20261214 | Draft | Must be rebased and re-audited before merge |
| #86 | feat/v4-content-catalog-reconciliation | Ready | Must be rebased and re-audited before merge |

PR #104 is the only candidate whose purpose is to remove the legacy stack from the canonical branch. The other open PR source branches must not be merged as-is after #104: their trees were classified as mixed or legacy and must be rebased, path-audited and retested first. PR #86 is not draft and requires particular caution.

Other open PRs currently target main or older intermediate branches rather than the canonical Frappe branch. They are not a safe integration path into the canonical branch.

## Frappe package and path corrections already made on the cleanup branch

1. Package identity is aligned: distribution name, hooks app_name and Python package are all egid_core.
2. The EGID Project Control Desk page was moved from the app-root page directory to the EGID Projects module package:
   frappe_app/egid_core/egid_projects/page/egid_project_control/
   This now matches the Page metadata module name.
3. The web route controller was renamed from egid-register.py to egid_register.py. Frappe v16 resolves the hyphenated route to an underscore Python controller.
4. Missing __init__.py package markers were added to the expert availability/session DocType folders and the EGID Projects page package.
5. The assistant endpoint test now imports egid_core.api.v1.assistant, matching the installed Frappe import path; the test filename now carries the egid_ prefix.
6. The root frontend/ directory and its unreferenced adapter/presentation sources were removed from the Frappe branch. The old tests that depended on App.tsx or Supabase migrations were removed from the active Frappe test tree; their historical stack remains on the archive branch.
7. The stale FRAPPE_FRONTEND_INTEGRATION document and generic unused manual cloud deployment/Conda workflows were removed from the cleanup branch.
8. Frappe runtime and browser workflows now copy the complete frappe_app package root into apps/egid_core, rather than manually copying only selected files.
9. All three disposable setup paths now install Frappe CRM before EGID Core, matching hooks.py required_apps.
10. The Frappe core checks no longer install or run the optional agent-runtime package; that service retains its own independent workflow.
11. A repository-layout contract test now checks app identity, modules.txt package mapping, DocType JSON/controller/package paths, Page module paths, web route controller names, public asset references, CRM install order and forbidden legacy artifacts.
12. Six Cairo WOFF2 subsets and the OFL license were moved from the repository root into `frappe_app/egid_core/public/fonts/`; `MANIFEST.in` packages them and portal CSS loads them from Frappe asset URLs.
13. The obsolete root service-catalog JSON duplicate and standalone-preview `robots.txt` were removed; the canonical service seed remains inside `egid_core/egid_services/`.
14. Portal browser acceptance now checks that Cairo regular and bold Arabic font faces load from the packaged Frappe assets.
15. Architecture, security, acceptance and execution documents now distinguish the Frappe-only branch from any external legacy preview data ownership; no production cutover is implied.
16. Agent Runtime review is restricted to the canonical Frappe branch and this cleanup branch; legacy React/SQL extensions are excluded, and its default ref is canonical.
17. CodeQL now scans the canonical Frappe branch. Validation workflows use per-ref concurrency groups to cancel superseded future runs. Copilot setup is manual-only, not an automatic PR check.

## Remaining repository and branch risks

- The canonical branch is still mixed until PR #104 is merged. Do not treat the cleanup branch's green result as proof that canonical is clean.
- main is still mixed and is currently unprotected according to GitHub branch metadata. It was not changed because it is outside this cleanup operation; branch-protection changes require a separate explicit decision.
- 42 mixed branches and 50 non-Frappe branches remain in EGID0. They are historical/work-in-progress branches, not safe sources for direct merges. They require a controlled disposition (archive, close associated PRs, or selectively port Frappe-only commits) rather than bulk rewriting.
- archive/react-supabase-original remains a separate branch in the same repository, not a separate repository. It is not a dependency of the Frappe branch.
- ktg2f7f8f5-boop/Frappe-EGID-TEST is a separate private test repository with main and fix/license-compliance-defer-native-permissions branches. It uses a standalone app-root layout and is not the canonical EGID0 product repository. It must not be merged or copied automatically; its own path/package checks should be reconciled separately.
- Uppercase legacy documentation filenames were not bulk-renamed. They are linked from other documents and must only be renamed after a complete inbound-link update. New documents use lowercase kebab-case.
- GIS storage remains an explicit architecture decision against the MariaDB transactional baseline; no PostGIS runtime is assumed.

## CI evidence and release gate

- The initial cleanup commit `b0f2e3ec4afa` failed 3 of 52 tests. The failures exposed stale frontend-adapter imports and an over-strict Desk Page controller assumption; those issues were corrected in the subsequent cleanup commits.
- Static Frappe Core run **2037** passed **58/58** tests on source snapshot `cce17e12c4a78bbd6221ed087a13eb2724a583a8`. The source distribution check verified `modules.txt`, hooks, portal assets and all 25 DocType definitions.
- The current audited branch snapshot is `68d4d35d6d97bac81c0c71d9e614a012abaa8abd`, with 371 tracked files and no root `fonts/`, `content/` or `robots.txt` preview artifacts. The changes after the static pass are the Frappe install-order guide and workflow concurrency settings; exact-head reruns remain required.
- Browser acceptance run **532** was still in progress on the source-equivalent snapshot; runtime validation run **1386**, Agent Runtime run **262** and CodeQL run **166** were queued at report time. Do not infer success from queued or in-progress runs.
- The optional Copilot setup workflow is manual-only and is not a required PR check while `main` remains untouched. The Frappe runtime and browser workflows independently validate the disposable installation path.
- A passing static check is not a successful Frappe runtime migration or browser acceptance. All required checks must pass on the same final HEAD SHA.
- PR #104 remains draft and unmerged. No deployment or production data operation has been performed.

## Branch and naming standard for future work

- Canonical Frappe product work: EGID-UNIFIED-FRAPPE-CORE.
- Existing cleanup PR branch: chore/frappe-only-repository-cleanup.
- Historical React/Supabase archive: archive/react-supabase-original.
- Future branches only after explicit approval: feat/<frappe-module>-<scope>, fix/<doctype-or-module>-<defect>, test/<scope>-<goal>, docs/<topic>-YYYYMMDD, archive/<stack>-<purpose>.
- Do not create generic version-only names such as v2/v3/v4 for new work.
- Do not merge an old branch without checking its base SHA, tree ownership, imports, workflows, extensions and CI on the rebased commit.
