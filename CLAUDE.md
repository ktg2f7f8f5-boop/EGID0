# Claude Code — EGID0 Entry Point

Read `AGENTS.md` and `docs/repository-layout.md` before any task. They are the authoritative instructions for architecture, paths, naming, branch policy, security, and release gates.

Work only in `ktg2f7f8f5-boop/EGID0`, on the one branch that the owner has authorized for the current task, with a draft pull request into `EGID-UNIFIED-FRAPPE-CORE`. Where the work stands: `docs/stages/RESUME.md`. Do not create other branches. Do not modify EGID1, EGID3, or `main`. Do not merge or deploy.

The active application is Frappe v16 + ERPNext v16 + Frappe CRM v16 + MariaDB 11.8. Do not restore React/Vite/Supabase files, dependencies, workflows, or migrations. The historical source snapshot exists only in the private archive repository.

Verify actual repository state and test output; do not assume completion from prior notes. Trace references before changing paths. Report exact changed paths, commit SHA, test/build results, CI URL, and unresolved risks.
