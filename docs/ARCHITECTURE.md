# EGID Architecture Baseline

**Authority:** `docs/ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md`.

## Active application
- Frappe Framework v16 is the primary application shell and server-side business layer.
- ERPNext v16 provides adopted ERP, accounting and project capabilities.
- Frappe CRM v16 provides leads, deals, contacts, organizations and follow-up activities.
- The EGID custom Frappe app contains industrial-domain workflows not already available natively.
- Frappe Desk serves staff/administration; Frappe Web Portal serves customers and approved experts.
- MariaDB is the target transactional database.

## Legacy boundary
React/Vite source, Supabase client code, historical SQL migrations and the standalone preview are preserved on the separate EGID0 branch `archive/react-supabase-original`. The active Frappe branch contains no such application or migration paths. The archive is not an active build/runtime dependency and must not be imported, copied into this branch, executed, deployed or used as a second writer. Historical migrations are evidence only; do not apply them to production.

## Domain and security invariants
- Modular monolith with explicit boundaries among CRM, Assets, Brokerage, Services, Projects, Finance, Compliance and Operations.
- Enforce authorization on every server request and document operation. UI visibility is never authorization.
- Keep industrial assets, brokerage mandates/deals, service requests, projects and financial records as distinct linked records.
- Reuse Frappe native timeline, Comments, Version history, Communication, assignments, files, reports and print formats where suitable.
- Sensitive approvals record human actor, timestamp, decision and reason.
- GIS/PostGIS remains deferred and must not block core delivery.

## Experience
- Product identity: **EGID / بوابة مصر للتنمية الصناعية**.
- Tagline: **المنظومة الموحدة / من الفرصة إلى التشغيل — منظومة واحدة**.
- Arabic/English, RTL/LTR, responsive layouts and A4 bilingual exports are acceptance requirements.
- Preserve approved visual identity and interaction patterns; do not redesign approved screens as part of backend cleanup.
- AI outputs remain drafts/recommendations until an authorized human approves them.
