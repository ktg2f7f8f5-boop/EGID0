# Architecture Decision Log

## Accepted product and governance decisions
- EGID is a centrally governed industrial brokerage and lifecycle platform, not an open self-service listings marketplace.
- Initial real-estate scope: industrial assets.
- Arabic and English are first-class, including RTL/LTR and bilingual printing/export.
- Structured data intake is the default; no general customer file uploads.
- Media publishing is administration-controlled.
- Synthetic demo data only in tests.
- Consequential AI recommendations and actions require human review; agents cannot authorize contracts, payments, publishing, merges or deployment.

## Accepted application architecture — 12–17 December 2026
- ADR-002: Frappe Framework v16 is the sole active EGID business application.
- ERPNext v16 and Frappe CRM v16 are installed on the same Frappe site with EGID Core.
- MariaDB 11.8 is the active transactional database and system of record.
- Frappe Desk is the staff/administration interface; Frappe Web Portal is the customer/expert interface.
- The EGID custom app is `frappe_app/egid_core`; DocTypes, controllers, APIs, hooks, permissions and workflows belong there.
- No React/Vite application, Supabase client, Supabase migrations, or parallel business backend is part of the active branch.
- The historical React/Vite/Supabase snapshot is preserved on `archive/react-supabase-original` only; it is not an active dependency or migration source.
- The optional AI review/supervision sidecar is isolated under `agent-runtime/`; it is not a transactional system of record and is not required to install or run Frappe.
- The modular monolith module registry and scaffolding are defined in `frappe_app/egid_core/modules.txt`.
- Full rules and release gates: `docs/ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md`.

## Pending explicit decisions
- Production hosting, domain and environment topology.
- Backup/restore policy and production operations.
- GIS spatial-storage implementation compatible with the accepted Frappe + MariaDB baseline; do not assume a Supabase/PostGIS runtime or silently substitute a different GIS backend.
- Privacy notice, consent language and retention periods.
- Payment provider and production settlement workflow.
- Final module-specific fees, commissions and service-level commitments.
