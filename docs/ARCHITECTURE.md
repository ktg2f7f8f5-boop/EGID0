# EGID Architecture Baseline

**Authority:** `docs/ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md` is the accepted target architecture and supersedes the earlier PostgreSQL/React-primary model recorded here.

## Current target

- Frappe Framework v16 is the primary application shell and server-side business layer.
- ERPNext v16 provides accounting, projects and adopted ERP capabilities.
- Frappe CRM v16 provides leads, deals, organizations, contacts and sales activities.
- The EGID custom app contains industrial-domain workflows not already available in native apps.
- Frappe Desk serves staff and administration; Frappe Web Portal serves customers and approved external experts.
- MariaDB is the target transactional store. Legacy Supabase remains a transitional writer only for domains not yet cut over; no dual-write is allowed.

## Design and domain invariants

- Modular monolith first; keep explicit domain boundaries within one Frappe site.
- Enforce authorization on every server request and document operation. UI visibility is never an authorization boundary.
- Keep industrial assets, brokerage mandates/deals, service requests, projects and financial records as distinct linked business records.
- Reuse Frappe's native document timeline, Comments, Version history, Communication, assignments, attachments and Workflow before creating parallel facilities.
- Sensitive approvals and financial actions record the human actor, timestamp, decision and reason. Standard Version history is operational history, not a substitute for append-only financial/legal evidence where required.
- Integrations remain behind server-side adapters. AI outputs are drafts or recommendations until an authorized human approves them.
- GIS/PostGIS remains deferred and must not block core delivery.

## Experience and documents

- Product identity: **EGID / بوابة مصر للتنمية الصناعية**.
- Tagline: **المنظومة الموحدة / من الفرصة إلى التشغيل — منظومة واحدة**.
- Arabic and English are first-class; test RTL/LTR at Desk, Portal, forms, reports and A4 print/export.
- Preserve the approved navy/gold identity, hierarchy, spacing, typography and responsive behavior. Do not introduce a parallel visual system or redesign approved screens as part of backend work.
- Keep internal notes, staff comments, audit history and customer-visible communication in separate visibility scopes.
- GitHub Pages is a static legacy preview, not a Frappe runtime. Production hosting, secrets, backups and monitoring remain separately governed.
