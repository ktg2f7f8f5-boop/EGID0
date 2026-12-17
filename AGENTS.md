# EGID0 — Repository Agent Instructions

## Authority and scope
- Official repository: `ktg2f7f8f5-boop/EGID0`.
- Target branch: `EGID-UNIFIED-FRAPPE-CORE`; perform implementation in a focused working branch and submit a reviewable PR to the target.
- Never access or modify EGID1.
- Never merge to `main`, deploy, or mutate production infrastructure without explicit user approval.
- Use synthetic/demo data only. Never commit credentials, real customer data, identity documents or payment evidence.

## Accepted architecture
- Primary application: Frappe Framework v16 with ERPNext v16, Frappe CRM v16 and the EGID custom app.
- Target transactional system of record: Frappe DocTypes on MariaDB.
- Frappe Desk is the staff/admin interface; Frappe Web Portal is the customer/expert interface.
- React/Vite/Supabase and their historical SQL migrations are isolated under `legacy/react-supabase/`. This archive is not an active dependency, build, import, writer or deployment target. Do not add features there or restore its dependencies.
- Do not dual-write or apply archived Supabase migrations. A domain cutover requires reconciliation, permission tests, rollback planning and explicit acceptance.
- Agent runtime is a separate support layer, not the system of record. Consequential actions require human approval.
- EGID is a controlled industrial brokerage/lifecycle platform, not an open self-service marketplace.

## Security
- Enforce authorization on every server request and document operation; UI visibility is not authorization.
- Preserve least privilege, owner isolation, audit evidence and explicit approval gates.
- Treat Administrator as a Frappe break-glass identity; application hooks cannot negate the framework bypass. Audit its use.
- Never weaken permissions or tests merely to make CI pass.

## Execution protocol
1. Confirm repository, working branch, target branch, HEAD SHA and file versions before editing.
2. Read project charter, implementation baseline, domain requirements, module map, security baseline, ADRs and relevant runbooks.
3. Separate proven defects from hypotheses and cite exact source/test evidence.
4. Make the smallest safe change; preserve unrelated completed work.
5. Run focused tests, static checks, disposable Frappe runtime and browser acceptance as applicable.
6. Review the diff for accidental legacy imports, secrets, data leakage and unrelated changes.
7. Commit to a focused working branch and open/update a PR to `EGID-UNIFIED-FRAPPE-CORE`. Do not merge.
8. Report exact paths, SHA, tests and CI run URLs. Never claim an unobserved test passed.

## Release gates
- Frappe v16 app installation and migrations on disposable MariaDB.
- DocType/controller/workflow and role/record-ownership tests.
- Desk/Portal Arabic RTL and English LTR, responsive/mobile and accessibility checks.
- Browser end-to-end acceptance.
- Security review and verified backup/restore.
- Integrated staging sign-off before any production decision.
