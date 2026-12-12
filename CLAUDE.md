# EGID0 implementation instructions

Read `AGENTS.md` first, then `docs/ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md` and `docs/EGID_RECONCILIATION_STATUS_2026-12-12.md`.

Continue only on the explicitly authorized reconciliation branch `codex/egid-core-preservation-reconcile` unless the owner authorizes another branch. Preserve `main`, EGID1, the original `EGID-UNIFIED-FRAPPE-CORE` branch, and the frozen v29/RC6 reference files.

Frappe v16 is the primary application and business-logic target; Frappe Desk/Portal are the default operating surfaces. React is a specialist UI only where approved. Supabase remains transitional for existing preview domains until an explicit per-domain cutover. Never introduce dual writes.

Do not merge, deploy, execute live migrations, change production services, or expose secrets. Use isolated MariaDB/PGlite tests and record exact evidence. Keep all pull requests Draft until the reconciliation and acceptance gates are complete.
