# EGID0 — Repository Agent Instructions

## Authority and repository scope
- This file is the authoritative repository-level instruction set for all coding agents.
- `CLAUDE.md` is a short entry point that delegates to this file; it must not define a competing workflow.
- Official repository: `ktg2f7f8f5-boop/EGID0`.
- Active implementation branch: `EGID-UNIFIED-FRAPPE-CORE`.
- EGID1 is a separate protected repository/project. Never access, copy from, modify, or otherwise interact with EGID1.
- Do not commit to or merge into `main`. Do not deploy or change production infrastructure as part of branch implementation.
- Supabase production is out of scope for mutations. Never apply migrations, alter live schemas/policies, change users/roles, storage, secrets, or project settings. Use staging and a verified backup before any future migration work.
- Use synthetic/demo data only. Never introduce real personal, identity, payment, credential, or confidential data.

## Accepted architecture
- P1 is the operational launch foundation: React 19 + TypeScript + Vite 7, with `App.tsx` as the unified application entry point and Supabase/PostgreSQL as the sole operational source of truth for authentication, authorization, brokerage, deals, and services.
- Do not introduce a parallel operational database in P1.
- P2 extracts validated capabilities from the frozen v29/RC6 HTML references into maintainable TypeScript. Do not port them literally or treat the standalone HTML as the production application.
- Agent runtime is an internal operational support layer. Agents may analyze, audit, recommend, and draft; sensitive decisions and actions require human approval and an auditable record.
- P3 introduces Frappe Framework v16 as the back-office/ERP layer, without creating a second competing operational source of truth.
- Preserve the integrated, industrial-only EGID model. Offers are reviewed and verified by EGID before publication; this is not an open self-service listings marketplace.

## Security and data rules
- Enforce authorization on the server/database boundary; frontend visibility is not authorization.
- Preserve least privilege, RLS, ownership isolation, and append-only evidence/audit history where specified.
- Sensitive approvals must record the human actor, timestamp, decision, and reason.
- Never weaken production permissions to make a local test pass. Prefer correcting test fixtures so they faithfully model the intended migration and execution context.
- Never add secrets, credentials, real customer data, or payment evidence to source control.
- Do not add dependencies without documenting the need and obtaining owner approval.

## Execution protocol
1. Confirm repository, authorized branch, current HEAD SHA, and relevant file versions before editing.
2. Read the project charter, implementation baseline, domain requirements, module map, security baseline, acceptance criteria, readiness report, and relevant execution plans when present.
3. Distinguish confirmed defects from hypotheses. Cite exact files, definitions, test output, and CI evidence.
4. Make the smallest safe change that addresses the confirmed defect. Preserve existing behavior outside the approved scope.
5. Run focused tests first, then the complete test suite and production build where the environment permits.
6. Review the final diff for security regressions, secrets, data leakage, and unintended scope.
7. Commit only to `EGID-UNIFIED-FRAPPE-CORE`. Do not merge to `main`.
8. Report exact changed paths, commit SHA, test commands/results, CI run URL, and any unresolved risks. Never claim a command passed unless it actually ran and its output was observed.

## P0 priorities
- P0-1: unify agent instructions under this root `AGENTS.md`; keep `CLAUDE.md` as a pointer to it and align supporting documentation.
- P0-2: repair the failing EGID UI smoke tests in GitHub Actions without disabling or bypassing tests; ensure the preview build step runs.
- P0-3: audit the eight known side branches and extract only verified, necessary changes. Do not merge whole branches without file-level review.

P0-2 and P0-3 implementation work follows establishment of P0-1. Preliminary read-only diagnosis may be performed to inform P0-1.

## Release gates — no main merge before all pass
- Gate 1 — Build and static checks: UI smoke tests, Python tests/compilation, DocType JSON validation, and JavaScript/TypeScript checks.
- Gate 2 — Application UI: `App.tsx`, navigation, Arabic RTL/English LTR, forms, responsive layouts, and mobile safe areas.
- Gate 3 — Supabase staging: schema review, RBAC, RLS, and ownership-isolation tests.
- Gate 4 — Security and recovery: security review plus verified backup/restore.
- Gate 5 — Integrated staging sign-off: end-to-end acceptance before any main-branch merge.

## Eight-branch audit inventory

| Branch (reviewed against `EGID-UNIFIED-FRAPPE-CORE` at `8f56f1ca300307e7378ecf6d1c426c50d827134d`) | Decision | Rationale / retained scope |
|---|---|---|
| `fix/egid0-vite-pages-deployment` | Archive; no port | `base: './'` and `public/.nojekyll` already exist on the active branch; old Pages workflow and docs are not required. |
| `security/remediation-phase-1` | Port three password tests only | Unicode code-point length, backslash/quote/backtick symbols, and emoji-not-punctuation; do not replace `App.tsx` or CI workflow. |
| `codex/egid0-p0-hardening` | Selective port | 30k context limit, prioritized file selection, workflow-only `.github` access, conservative secret detection, and focused tests; no wholesale `api.py` or agent runtime replacement. |
| `codex/egid0-controlled-implementation` | Port client-only message policy with new timestamp | `20261212170000_restore_client_only_message_insert.sql`; no PostGIS migration; security-contract test targets final policy. |
| `feature/ui-foundation-dark-light-dictionary-contact` | Defer to P1 review | No `App.tsx` wholesale merge; review `UiFoundation` and CSS only if integration gaps are confirmed. |
| `feature/full-platform-demo-fixtures-20261207` | Keep isolated / no product merge | Standalone synthetic demo fixture only; do not merge HTML into React product path. |
| `publish/egid0-preview-20261207` | Retain documentation selectively | `EGID0_MASTER_PRODUCT_AND_OPERATING_SPEC_AR.md` is a P1 reference candidate; standalone preview HTML is not product code. |
| `architecture/egid0-structure-v2` (`8035de9`, 0 ahead) | Archive after ref check | No commits ahead of baseline; no file port indicated by compare. |

- `fix/egid0-vite-pages-deployment`
- `security/remediation-phase-1`
- `codex/egid0-p0-hardening`
- `codex/egid0-controlled-implementation`
- `feature/ui-foundation-dark-light-dictionary-contact`
- `feature/full-platform-demo-fixtures-20261207`
- `publish/egid0-preview-20261207`
- `architecture/egid0-structure-v2`

Branch ahead/behind counts are not mergeability evidence. Re-check current refs and review every changed file before cherry-picking or porting anything.

## Required completion report
- Repository, branch, base SHA, final SHA
- Files inspected and changed
- Findings and fixes, with evidence
- Exact test/build commands, results, and exit codes
- CI workflow/run URL and job/step outcomes
- Unresolved risks and owner decisions required
- Explicit confirmation that EGID1, `main`, and production Supabase were untouched
