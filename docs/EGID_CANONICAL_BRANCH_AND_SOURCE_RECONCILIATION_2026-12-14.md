# EGID canonical branch lock and source reconciliation — 2026-12-14

## Binding execution decision

- **Only implementation repository:** `ktg2f7f8f5-boop/EGID0`
- **Only working / integration branch:** `EGID-UNIFIED-FRAPPE-CORE`
- **Target:** Frappe v16 native application.
- **Frontend rule:** Frappe-native UI and JavaScript only; no React, JSX, Vite/React product surface, or parallel V4 shell.
- **Merge rule:** All accepted code, tests, assets, schemas, and documentation are committed directly to the canonical branch after source review. No feature work is continued on source branches. Source branches are read-only references.
- **Release rule:** CI green is required before acceptance; a branch commit is not a live Frappe deployment. Do not change hosting or production data as part of source reconciliation.

This decision supersedes branch-selection ambiguity in prior conversations and reports. Do not create or switch to another implementation branch unless the owner explicitly changes this decision.

## Repository inventory

The connected GitHub account exposes these EGID-related repositories:

| Repository | Current disposition |
|---|---|
| `EGID0` | Sole implementation destination. |
| `EGID3` | Read-only source of reusable requirements and selected reference code. Adapt to EGID0's DocTypes, APIs and roles; never bulk-copy its app. |
| `EGID1` | Protected preservation repository. Read-only; no edits, merges, cleanup, or deployment changes. |
| `EGID` | No additional implementation tree was found in the inspected default branch. |
| `experts-broker` | No additional implementation tree was found in the inspected default branch. |
| `verbose-goggles` | Contains README / sample data only; sample expert SQL is not production source and is not imported. |

EGID3 default branch inspected: `codex/egid3-phase3-foundation` (173 tree entries). EGID3 has seven branches; the native-Frappe, bridge-auto-config and UV4/GIS branches remain reference-only. EGID0 has 87 branches. No branch is to be treated as a second workstream.

## Canonical branch comparison findings

Comparisons used `EGID-UNIFIED-FRAPPE-CORE` as base. Divergent branch commit counts are not proof that a branch is more complete; compare file-level behavior, dependencies, permissions, tests and current CI.

| Source branch | Finding | Disposition |
|---|---|---|
| `codex/egid0-egid3-frappe-reuse-audit-20261214` | Adds a source audit document only. The audit's conclusions are reconciled in this document. | Keep as reference; no code merge. |
| `codex/egid0-frappe-client-registration-complete-20261214` | Behind canonical with no unique commits. Native onboarding implementation and tests already exist in canonical. | No port required. |
| `feat/frappe-portal-industrial-map` | Earlier portal version omits current financial disclosure gates and current CAD boundary evidence safeguards. | Keep canonical portal; do not overwrite. |
| `feat/v16-rc7-content-parity-2026-12-13` | Earlier catalogue UI version; canonical includes richer CAD transformed-vertex evidence, map URL allowlisting and bilingual rendering. | Keep canonical UI. |
| `feat/v4-content-catalog-reconciliation` | Content and installation work is already represented in canonical; candidate workflow client is older and shorter. | No code replacement. Review missing documentation separately if needed. |
| `feat/customer-guided-assistant-navigation-2026-12-13` | Its relevant paths are already present in canonical. | No port required. |
| `fix/frappe-permission-ci-2026-12-09` | Legacy DocType paths and model names differ from the current modular EGID0 app. | No bulk merge; use only as historical test reference. |
| `codex/egid-core-frappe-mariadb` | Divergent older Frappe scaffold with a parallel legacy domain model. | No bulk merge. |
| `codex/egid-core-preservation-reconcile` | Divergent older model, including legacy payment/project/service DocTypes and agent runtime. | No bulk merge; review any isolated requirement against canonical controls. |
| `codex/egid0-p0-hardening` | Mostly agent-runtime and React/App.tsx track; canonical agent API has stronger current security contract. | No replacement or bulk merge. |
| `codex/egid0-controlled-implementation` | Contains PostGIS migrations and earlier implementation notes. GIS/PostGIS remains deferred by owner direction. | Do not port deferred migrations. |
| `security/remediation-phase-1` | Older React UI and password tests; canonical password policy is already present. | No port required. |
| `fix/egid0-white-screen-guard`, `feat/iphone-app-navigation`, React UI foundation and brokerage feature branches | Changes are tied to the older React/Vite product surface. | Preserve requirements only; do not reintroduce React. |
| `feature/full-platform-demo-fixtures-20261207` | Static demo fixtures, not operational records. | Do not merge demo data into live domain records. |
| `fix/v16-opportunity-map-links-reference-2026-12-13`, `feat/customer-guide-nav-rc7-20261213` | Behind canonical with no unique commits. | No port required. |

## EGID3 source-to-canonical mapping

EGID3 uses app `egid`, role names such as `EGID Investor` / `EGID Service Provider`, and legacy DocTypes. EGID0 uses `frappe_app/egid_core`, `EGID Client` / `EGID Expert`, and its own canonical project and service-request model.

| EGID3 material | EGID0 canonical position | Decision |
|---|---|---|
| Expert session and availability DocTypes / API | EGID0 now has `EGID Expert Session`, `EGID Expert Availability`, native APIs, linked approved expert profiles, owner scoping, availability checks and overlap locking. | Retain EGID0 adaptation. Do not copy EGID3 files verbatim. The customer/expert-facing Frappe UI and runtime acceptance remain follow-up work. |
| Expert session JavaScript panel | EGID3 panel expects the old `EGIDApi` / V4 bridge contract. | Port interaction requirements only; implement against EGID0 Frappe v16 APIs and native portal. |
| Investor registration | EGID0 has `EGID Client Onboarding`, public application/status flow, hashed tracking token, rate limits, human verification and least-privilege role grant. | Canonical implementation already exists; no duplicate registration DocType. |
| Appointments | EGID0's service-request / consultation booking flow already owns consultation timing and payment-evidence boundaries. | Do not add a parallel Investor Appointment model. Check site-visit scheduling as a separate gap only if required. |
| Investor Journey | EGID0's `EGID Project` lifecycle and linked records are canonical. | Do not add a parallel journey DocType. |
| Portal / service catalogue / asset APIs | EGID0 has the current bilingual catalogue, controlled publication, customer portal, verified asset projection and CAD review gates. | Preserve EGID0 versions. |
| EGID3 finance handoff | EGID0 has its own external-settlement evidence and owner/finance approval gates. | Do not import an alternate finance ledger or payment collection flow. |
| EGID3 Frappe CI | EGID0 has its own Frappe v16 + MariaDB runtime and static workflows. | Keep one CI pipeline set. |

## Immediate completion queue on the canonical branch

1. Continue the expert scheduling UI as Frappe-native portal / Desk components using the already adapted EGID0 API; do not mount the legacy V4 adapter.
2. Complete runtime tests for expert assignment, expert availability, session visibility, transition guards and concurrent booking.
3. Resolve and document the EGID timezone before enabling customer-facing scheduling.
4. Verify the canonical branch head and run current static checks, Frappe v16 install/migrate and full test suite.
5. Review any newly discovered source file by exact path and dependency contract, then commit only its adapted form to this branch.

## Preservation and non-regression rules

- Never modify `EGID1`.
- Never continue implementation on source branches after extracting a reviewed item.
- Never merge a whole branch based only on ahead/behind counts.
- Never import sample users, sample experts, synthetic appointments, fake offers, or local-only financial state into operational records.
- Do not enable GIS/PostGIS, hosting, production migration, external payment processing, or a new frontend framework as a side effect of consolidation.
- Record every accepted source, destination path, adaptation and test result in this repository.
