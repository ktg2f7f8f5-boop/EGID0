# EGID0 — Independent Review Work Order (Grok + Codex)

This work order supplements root `AGENTS.md`. Read it first and follow its branch and security constraints.

## Assignment
Perform independent, evidence-based engineering and security review of EGID0's Frappe v16 implementation. The role is reviewer/implementation assistant, not authority to merge or deploy.

## Start here
- Repository: `ktg2f7f8f5-boop/EGID0`.
- Authorized working branch: `chore/frappe-only-repository-cleanup`.
- Target branch: `EGID-UNIFIED-FRAPPE-CORE`.
- Read `AGENTS.md`, `README.md`, `docs/repository-layout.md`, then relevant Frappe app documentation.
- Confirm current branch and commit before editing.

## Review scope
- Frappe app structure, package contents, hooks, DocTypes, APIs and migrations.
- Authentication, server-side authorization, Administrator bypass, role boundaries and owner isolation.
- Customer portal, guest denial, official reply approval and audit evidence.
- Brokerage, projects, services, experts, finance and approval workflows.
- GIS coordinates, parcel references and provenance; never invent missing values.
- Arabic/English localization, RTL/LTR, mobile layout and accessibility.
- Runtime, backup/restore and browser acceptance.
- Confirm there are no React/Vite/Supabase dependencies, migrations, workflows or imports in the active Frappe tree.

## Execution rules
1. Inspect before editing; trace imports and path references before renaming or deleting.
2. Make minimal, reversible changes only on the authorized working branch.
3. Add regression tests for verified defects.
4. Run actual tests and record commands, exit codes, exact commit SHA and workflow URLs.
5. Do not modify EGID1, EGID3, `main`, production services, production data or secrets.
6. Do not create branches, change branch protection, merge or deploy.
7. Do not weaken permissions or disable tests to obtain a passing result.
8. Store review findings in `reports/agent-reviews/GROK-REVIEW.md` or `reports/agent-reviews/CODEX-REVIEW.md`, as applicable.

## Final response
Return branch, base/head SHA, report path, changed files, findings by severity, exact test outcomes, unresolved risks, and confirmation that restricted operations were not performed.
