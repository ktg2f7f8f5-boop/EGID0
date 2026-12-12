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

## Pending explicit decision
- Production hosting and domain.
- Production database/auth configuration and backup policy.
- Privacy notice, consent language, and retention periods.
- Payment provider and production settlement workflow.
- Final module-specific fees, commissions, and service-level commitments.


## Accepted target architecture — ADR-002 (2026-12-12)
- Frappe Framework v16 is the primary application shell and domain backend.
- Frappe Desk is the internal operating surface; Frappe Web Portal is the default client/expert surface.
- React remains available for specialist high-interaction experiences, not as a duplicate ERP/admin layer.
- MariaDB/DocTypes become the transactional source of truth domain by domain after migration and acceptance.
- Supabase is transitional for existing EGID0 preview domains until explicit cutover; no dual writes.
- ERPNext v16 is an optional integrated finance/procurement/stock layer after domain and permission mapping.
- v29/RC6 is a frozen feature reference, not a production template.
- This decision supersedes earlier React/Supabase-first target assumptions. Earlier ADRs remain historical records of the interim implementation state.
