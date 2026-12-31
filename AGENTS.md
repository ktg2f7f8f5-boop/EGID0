# EGID0 — Repository Agent Instructions

## Authority and branch scope
- Repository: `ktg2f7f8f5-boop/EGID0`.
- Canonical target branch: `EGID-UNIFIED-FRAPPE-CORE`.
- The cleanup branch of PR #104 is merged and closed. Work goes on the one branch that the owner has authorized for the current task, one stage at a time, with a draft pull request. Where the work stands: `docs/stages/RESUME.md`.
- Do not create other branches or change branch protection without explicit approval.
- Never modify EGID1, EGID3, or `main`.
- Do not merge, deploy, or mutate production infrastructure without explicit user approval.
- Use synthetic/demo data only. Never commit credentials, real customer data, identity documents or payment evidence.

## Accepted architecture
- Sole active business application: Frappe Framework v16 with ERPNext v16, Frappe CRM v16 and EGID Core.
- Transactional system of record: Frappe DocTypes on MariaDB 11.8.
- Frappe Desk is the staff/admin interface; Frappe Web Portal is the customer/expert interface.
- No React, Vite, Supabase client, Supabase migrations, Node application manifest, or parallel frontend/backend belongs in this branch.
- The original React/Supabase source snapshot is preserved only in the private archive repository; do not import, copy, build, or deploy it from the Frappe branch.
- All application UI, templates, controllers, JavaScript and CSS must live inside `frappe_app/egid_core/` and be registered through Frappe hooks or page metadata. No repository-root `frontend/` directory or standalone web application belongs in this branch.
- `agent-runtime/` is an optional, isolated AI review/supervision sidecar. It is not the ERP, system of record, or a prerequisite for Frappe installation. It cannot perform business writes, payments, merges, or deployments.
- EGID is a controlled industrial brokerage/lifecycle platform, not an open self-service marketplace.

## Security
- Enforce authorization on every server request and document operation; UI visibility is not authorization.
- Preserve least privilege, owner isolation, audit evidence and explicit approval gates.
- Treat Administrator as a Frappe break-glass identity; application hooks cannot negate the framework bypass. Audit its use.
- Never weaken permissions or tests merely to make CI pass.

## Execution protocol
1. Confirm repository, authorized branch, target branch, HEAD SHA and file versions before editing.
2. Read this file, README, repository layout, project charter, implementation baseline, domain requirements, security baseline and relevant runbooks.
3. Separate proven defects from hypotheses and cite exact source/test evidence.
4. Trace imports, paths, workflow references and tests before renaming, moving or deleting files.
5. Make the smallest safe change; preserve unrelated completed work.
6. Run focused tests, static checks, disposable Frappe runtime and browser acceptance as applicable.
7. Review the diff for accidental React/Supabase references, broken paths, secrets, data leakage and unrelated changes.
8. Commit only to the authorized existing working branch. Do not merge.
9. Report exact paths, SHA, tests and CI run URLs. Never claim an unobserved test passed.

## Release gates
- Frappe v16 app installation and migrations on disposable MariaDB.
- DocType/controller/workflow and role/record-ownership tests.
- Desk/Portal Arabic RTL and English LTR, responsive/mobile and accessibility checks.
- Browser end-to-end acceptance.
- Security review and verified backup/restore.
- Integrated staging sign-off before any production decision.
