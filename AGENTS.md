# EGID0 — Authoritative Agent Instructions

## 1. Architecture authority
- `docs/ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md` is the accepted target architecture and supersedes earlier React/Supabase-first target assumptions.
- Frappe Framework v16 is the primary application shell and business-logic backend.
- Frappe Desk is the internal operating surface for EGID staff, reviewers, finance, and management.
- Frappe Web Portal is the default customer/expert surface. React is allowed only for specialist, high-interaction experiences with a documented UX reason; it must not become a second administration system or duplicate business-rule owner.
- MariaDB/DocTypes are the target transactional source of truth after each domain passes an explicit migration and acceptance gate.
- Supabase remains the current writer for existing EGID0 preview domains until each domain is migrated and accepted. Do not add dual writes or expand parallel business rules in Supabase.
- ERPNext v16 may be integrated for accounting/procurement/stock where required, after entity and permission mapping. Do not assume ERPNext integration is complete merely because Frappe runs.
- The v29/RC6 HTML and ZIP are frozen feature references. Do not modify, publish, or treat them as the production application.

## 2. Repository and branch boundaries
- This repository is EGID0 only. Never access, read, copy from, modify, or otherwise interact with EGID1.
- Current reconciliation branch: `codex/egid-core-preservation-reconcile` (Draft PR #66).
- PR #63 is a separate Draft runtime-tested Frappe foundation; do not merge it automatically.
- Preserve `EGID-UNIFIED-FRAPPE-CORE` unchanged as the original source branch until every unique file and decision is reconciled.
- `main` is read-only for this workflow. No merge, release, production deployment, or Pages-source change without explicit owner approval.
- EGID3 is a separate repository/reference. Do not modify it unless the owner explicitly authorizes that repository and branch.

## 3. Security and operating constraints
- Authorization, tenant ownership, financial calculations, workflow transitions, and approval checks must be enforced server-side. UI visibility is never authorization.
- Every sensitive state change must be auditable with actor, timestamp, target, reason, and safe before/after metadata.
- A bank-transfer reference is not proof of payment. Finance review and a separate authorized confirmation step are mandatory.
- Brokerage assignment must validate broker/supervisor roles server-side and preserve maker-checker separation.
- AI agents are internal advisory/review tools. They may research, analyze, and draft; they may not independently approve payments, contracts, listings, customer-facing official replies, or other sensitive actions.
- Use synthetic data only. Never commit credentials, personal identity data, real customer records, bank references, or production secrets.
- Never expose service-role keys, database passwords, signing secrets, or privileged tokens to browser code or `VITE_*` variables.
- Do not apply Supabase migrations, mutate production schemas/data/settings, or change live roles/storage as part of repository work.
- GIS/PostGIS and CAD calibration are deferred; they must not block delivery of the core operating model.

## 4. Reconciliation and implementation protocol
1. Record repository, branch, HEAD SHA, and current workflow state before editing.
2. Read ADR-002, the reconciliation status, data-ownership contract, migration inventory, security baseline, and the relevant module/acceptance documents.
3. Compare source trees before copying. Preserve newer main-synced files; do not overwrite them with an older branch snapshot.
4. Keep legacy DocTypes and API contracts until a field mapping, migration, compatibility test, and rollback path exist. Do not create duplicate canonical records or dual-write.
5. Treat copied SQL migrations as source code only. Validate with PGlite or isolated disposable databases; never execute them against a live Supabase project.
6. Run the focused tests, full Node/contract suite, TypeScript/Vite build, Agent Runtime tests, and Frappe 15/16 compatibility tests where relevant. Record exact run IDs and results.
7. Do not claim browser acceptance from source tests or build success. Arabic/English RTL/LTR, iPhone safe areas, tablet, desktop, and every critical click path require separate browser acceptance.
8. Keep PRs Draft until all relevant gates pass. No automatic merge or deployment.

## 5. Current verified checkpoint
- Reconciliation PR: #66, branch `codex/egid-core-preservation-reconcile`.
- Current verified head is recorded in `docs/EGID_RECONCILIATION_STATUS_2026-12-12.md`.
- Latest verified Node/contract suite: 99/99 passed.
- Frappe 15 / MariaDB 10.11: 64 integration tests passed.
- Frappe 16.65.0 / MariaDB 11.8.10: 64 integration tests passed.
- EGID0 CI, build/delivery, Agent Runtime CI, CodeQL, and Datadog workflow passed on the recorded head.
- These results validate the current foundation only; they do not certify production readiness or completion of all EGID modules.

## 6. Required handoff
Every implementation session must record:
- Repository, branch, base/head SHA.
- Files added, changed, or deliberately held for reconciliation.
- Evidence and exact test/workflow results.
- Unresolved schema, role, API, and workflow conflicts.
- Owner decisions required.
- Explicit confirmation that EGID1, main, production databases, and production infrastructure were untouched.
