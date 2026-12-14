# EGID0 source-branch audit — 2026-12-14

- Canonical repository: `ktg2f7f8f5-boop/EGID0`
- Execution branch: `EGID-UNIFIED-FRAPPE-CORE`
- Audited branch head before this report: `e97e3870d330db2f0b38570aaa43cd450486800e`
- Scope: read-only comparison of the eight inventory branches plus architecture/roadmap review of EGID3.
- Boundaries: no merge, no deployment, no main/EGID1 changes, no production Supabase mutation.

## Current-head verification

- Prior static workflow run 581 on `8f56f1ca300307e7378ecf6d1c426c50d827134d` completed successfully, including UI smoke tests and preview build.
- Current head `e97e3870d330db2f0b38570aaa43cd450486800e` has two new runs at audit time:
  - Unified static checks: run 1440 / 49184947758 — in progress.
  - Frappe v16 + MariaDB 11.8 runtime validation: run 786 / 49184947734 — in progress.
- Do not treat the prior green run as current-head acceptance.

## Eight-branch comparison

All comparisons used `EGID-UNIFIED-FRAPPE-CORE` as base. Branches are divergent; no whole-branch merge is justified by ahead/behind counts.

| Source branch | Ahead | Behind | File-level disposition |
|---|---:|---:|---|
| `fix/egid0-vite-pages-deployment` | 5 | 1582 | Pages workflow and Vite path changes are deployment-sensitive; do not port into the protected preview flow without a separate release decision. |
| `security/remediation-phase-1` | 9 | 1550 | Contains App.tsx changes, password-policy tests and a security note. React UI changes are out of scope for the Frappe-first delivery; review password-policy logic separately before any selective port. |
| `codex/egid0-p0-hardening` | 35 | 1515 | Contains agent-runtime/API/test and password-policy additions. Candidate source only; inspect exact files and test compatibility before selective port. No bulk merge. |
| `codex/egid0-controlled-implementation` | 14 | 1474 | Contains message-policy and PostGIS migrations. PostGIS is deferred; message policy requires explicit reconciliation with official-reply governance before reuse. Do not port blindly. |
| `feature/ui-foundation-dark-light-dictionary-contact` | 11 | 1463 | UI foundation/CSS and App.tsx changes are from the React interface track; do not introduce a parallel React product layer. Preserve the requirements as Frappe UI acceptance criteria. |
| `feature/full-platform-demo-fixtures-20261207` | 6 | 1465 | Adds a standalone static demo HTML and test adjustments. Do not treat it as a live Frappe application or mix its synthetic data into operational records. |
| `publish/egid0-preview-20261207` | 6 | 1474 | Contains a broad Arabic product/operating specification and static preview files. The specification is useful as requirements evidence, but its branch/scope statements are stale and must be reconciled before copying into the canonical docs. |
| `architecture/egid0-structure-v2` | 0 | 1479 | No unique files reported by the comparison. No port required. |

## EGID3 reference findings

Reviewed EGID3 README, master architecture, implementation roadmap and security gates on `codex/egid3-phase3-foundation`.

- EGID3 explicitly states its GitHub Pages site is a static UI preview; it does not prove a live Frappe Bench/Site, database or running backend.
- Its architecture and roadmap are useful design references for Frappe v16, CRM, ERPNext, industrial asset verification, brokerage lifecycle, identity isolation and financial handoff.
- The EGID3 roadmap itself marks the appointment DocType as absent from its inspected source baseline while an appointments API was referenced. Therefore this is not a ready-to-copy completed feature.
- The EGID0 canonical branch already contains a Frappe brokerage API and a finance receipt flow that records externally settled evidence, requires an EGID Owner decision before Finance reconciliation, and returns reconciled/remaining amounts. This aligns with the rule that EGID does not collect or transfer funds.
- No EGID3 source code was copied during this audit. The repository's code-search index is unavailable, and file-level parity must be established before selecting code for transfer.

## Selective-port decisions

1. Keep the canonical branch fixed; do not merge any divergent branch wholesale.
2. Preserve the Frappe-only product direction. React/App.tsx and standalone demo changes are not implementation dependencies for this delivery.
3. Keep PostGIS/GIS deferred; do not import the candidate migration into this workstream.
4. Review agent-runtime and password-policy candidates against current canonical code and tests before any port.
5. Password policy is already present on the canonical branch; its current tests add Unicode, punctuation and sign-in/signup separation coverage. The side-branch copy is older, so no port is needed.\n6. The side-branch agent-runtime API is an older, narrower implementation: it lacks the canonical branch's trusted-human-principal signature, nonce replay protection, task delegation and supervision routes. Do not replace the canonical API with it.\n7. Reconcile the useful Arabic product specification with the current Frappe master plan, current user decisions and release boundaries before adopting it.
6. Treat any EGID3 code as reference material until its exact file, version contract, dependencies and tests are checked against the canonical Frappe v16 app.

## Acceptance still required

- Current-head static run 1440 must complete green, including tests and preview build.
- Current-head Frappe runtime run 786 must complete green through app install, migrations and tests on disposable Frappe v16 + MariaDB 11.8.
- Any selected port must be committed only to this branch, followed by focused tests and both CI workflows.
- No claim of production readiness, live deployment or live-site operation follows from source/CI results alone.
