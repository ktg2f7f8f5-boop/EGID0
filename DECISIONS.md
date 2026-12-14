# Architecture Decision Log

## Accepted
- Modular Monolith as the initial architecture.
- Five-layer separation: UI/portals, domain engines, shared engines, AI orchestration, PostgreSQL/PostGIS + platform services.
- EGID-operated integrated brokerage model.
- Initial real-estate scope: industrial real estate only.
- Arabic and English across the platform, including bilingual printing/export.
- Structured data intake as the default; no general customer file uploads.
- Media publishing restricted to administration.
- Synthetic demo data for initial testing.
- Audio test behavior: transcription plus protected retention of original recording.

## Accepted target architecture — 12 December 2026

- ADR-002: Frappe Framework v16 is the primary EGID application shell; Frappe Desk is the staff/administration interface and Frappe Web Portal is the default customer/expert interface.
- React is optional for specialist experience only; it is not a parallel administration application.
- Frappe/MariaDB is the target transactional system of record after controlled per-domain cutover. Existing Supabase preview ownership remains unchanged until each cutover is explicitly tested and accepted.
- The modular monolith module registry and scaffolding are defined in `frappe_app/egid_core/modules.txt`.
- Full rules and release gates: `docs/ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md`.

## Pending explicit decision
- Production hosting and domain.
- Production database/auth configuration and backup policy.
- Privacy notice, consent language, and retention periods.
- Payment provider and production settlement workflow.
- Final module-specific fees, commissions, and service-level commitments.
