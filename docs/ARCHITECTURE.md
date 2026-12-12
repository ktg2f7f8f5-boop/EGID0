# المرجعية المعمارية | EGID Target Architecture

## Decision authority
The accepted target is `ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md`. Frappe Framework v16 is the primary EGID application and operating shell. Earlier React/Supabase-first architecture notes describe the interim preview/runtime state and do not override ADR-002.

## Target logical architecture

```text
Frappe v16 — Primary Application Shell
  ├── Frappe Desk: EGID staff, reviewers, brokerage, projects, finance, management
  ├── Frappe Web Portal: clients, investors, experts, approved external parties
  ├── DocTypes + Workflows + RBAC/record permissions + Audit
  ├── Domain modules: CRM, Assets, Brokerage, Services, Projects,
  │                  Finance, Compliance, Operations, Governance
  └── MariaDB: transactional source of truth after domain cutover

Optional specialist React surfaces
  └── High-interaction experiences only, consuming Frappe APIs;
      no duplicated business rules, financial calculations, or authorization.

Transitional preview
  └── Existing React/Vite + Supabase paths remain operational until
      each domain has an accepted migration and rollback plan.

Integrations
  └── Maps/GIS, meetings, notifications, payments, search, AI,
      speech-to-text and approved external providers behind server adapters.
```

## Architectural rules
- Frappe v16.65.0 is the verified framework baseline; MariaDB 11.8.10 is the tested v16 database baseline.
- ERPNext v16 may provide accounting, procurement, stock, and financial ledgers after EGID domain ownership and permission mappings are accepted. ERPNext is not assumed to be installed in the EGID0 core merely because Frappe is tested.
- Each business entity has one canonical owner and one write path. No dual writes and no parallel financial or workflow engines.
- Authorization and tenant/organization ownership are enforced on the server for every request. Hiding controls in the UI is not security.
- Every sensitive state transition emits an audit event with actor, target, timestamp, reason, and safe before/after metadata.
- Payment-reference submission is not payment verification. Finance review and a separate authorized confirmation step remain mandatory.
- Brokerage assignment uses server-side role checks and maker-checker separation.
- Integrations are behind adapters. Provider credentials and privileged keys remain server-side.
- AI agents are internal advisory/review tools. Outputs are drafts until an authorized human approves them; agents cannot independently approve, publish, settle, or send official customer replies.

## Transitional data boundary
- Existing Supabase-backed EGID0 preview modules remain the current writer until a domain-specific Frappe migration is completed, tested, reconciled against live schema history, and accepted.
- Copied Supabase migrations are source artifacts only. Never replay or apply them to the live project as part of this work.
- After cutover, Frappe/MariaDB becomes the sole writer for that domain; the Supabase path is retired or read-only by an explicit release plan.

## Domain boundaries
- Identity and organizations
- Industrial assets and verification
- Brokerage mandates, cases, negotiation, deals and commissions
- Services and service-responsibility assignments
- Industrial projects, phases and tasks
- Licensing, compliance, engineering and utilities
- Experts, consultations and inspection bookings
- Finance, payment references and accounting handoffs
- Communications, notifications and customer support
- Governance, audit and internal AI operations

## Bilingual and responsive UX
- Arabic and English are first-class locales; RTL/LTR applies at component and document level.
- Canonical content is independent of display language; glossary terms and translations are versioned and reviewable.
- A4/PDF/Excel outputs preserve bilingual labels and stable field order.
- Phone, iPhone safe areas, tablet, desktop, and landscape layouts require browser acceptance before release.

## Deferred scope
GIS/PostGIS, CAD calibration, and coordinate import remain deferred until the core domain, identity, permission, and workflow gates pass. They must not block core delivery.
