# ADR-002 — Frappe v16 Primary Application Architecture

**Status:** Accepted Frappe-only branch architecture; disposable CI validation, not production deployment  
**Date:** 12 December 2026  
**Scope:** EGID0 / `EGID-UNIFIED-FRAPPE-CORE` only  
**Supersedes:** The React-primary presentation decision in ADR-001 for the target product architecture. It preserves the data-ownership boundary for any legacy preview that may remain deployed outside this branch.

## 1. Decision

Frappe Framework v16 is the primary EGID application shell and operational interface.

- **Staff and administration:** Frappe Desk is the default and authoritative staff interface.
- **Customers and external experts:** Frappe Web Portal is the default customer-facing interface, branded as EGID and delivered in Arabic/English RTL/LTR.
- **React:** excluded from the current target architecture and implementation scope. Frappe Desk and Frappe Web Portal provide the staff and customer experiences. The existing React/Supabase preview is legacy reference material during migration only; no new product capability is to be built in React. Reconsider React only through a separately approved architecture exception backed by a proven Frappe limitation.
- **ERP/application backend:** Frappe v16 application services, permissions, workflows, background jobs and APIs.
- **Target transactional system of record:** Frappe DocTypes on MariaDB, domain by domain after controlled migration and acceptance.
- **Agent Runtime:** separate execution/agent metadata store; no canonical customer, asset, deal, payment or project records. Human approval remains mandatory for consequential business changes.

## 2. Transition state — do not confuse target with current runtime

The active `EGID-UNIFIED-FRAPPE-CORE` source branch is Frappe-only: no React/Vite application, Supabase client, Supabase migration or Supabase write path is included in its active tree. Historical source is preserved on `archive/react-supabase-original`. If an already-deployed legacy preview remains active outside this branch, its existing data-ownership contract is not changed by this ADR; each such domain remains on its current owner-approved writer until a specific Frappe cutover is approved and tested. This branch does not access or mutate any production service, data or Supabase project. Therefore:

1. Any legacy preview domain that remains deployed outside this branch keeps its existing authoritative writer until an owner-approved domain cutover. This is an external operational boundary, not an active dependency or writer in this branch.
2. Frappe DocTypes on MariaDB are the active implementation and target transaction model in this branch; CI validates them on disposable sites only. They are not described as production-deployed until a persistent staging/production cutover is separately approved.
3. No dual-write, shadow-write to a second canonical table, or unsupervised synchronization is permitted.
4. A domain cutover requires inventory, field mapping, stable-ID strategy, migration rehearsal, row/count/checksum reconciliation, permission tests, read/write switch, rollback plan and explicit acceptance.
5. After an owner-approved cutover, disable the old write path for that domain. Read-only compatibility projections may remain temporarily with documented ownership.
6. No Supabase production migration, schema mutation, or production switch is authorized by this ADR.

This preserves a single authoritative writer at every point in the transition, rather than pretending the target architecture is already deployed.

## 3. Application structure

The Frappe app is organized as a modular monolith. Module boundaries are explicit; modules share one Frappe site, identity/permission framework and MariaDB database.

| Frappe module | Responsibility |
|---|---|
| EGID Core | app foundation, shared settings, health/context APIs and platform contracts |
| EGID CRM | organizations, customers, contacts, inquiries and customer relationship |
| EGID Assets | industrial land, factories, warehouses, workshops, verification and publication |
| EGID Brokerage | mandates, matching, viewings, offers, negotiations, deals and commissions |
| EGID Services | service catalogue, consultations, experts and external offices |
| EGID Projects | feasibility, project plans, engineering, licensing coordination and milestones |
| EGID Finance | payment references, manual review, invoices, financial ledgers and settlements |
| EGID Compliance | licenses, approvals, legal/accounting/tax case tracking and controlled documents |
| EGID Operations | procurement, HR/labor, logistics, marketing, distribution and operating tasks |
| EGID Governance | audit, dictionaries, policies, human approvals and AI-agent supervision |

The existing industrial asset and inquiry DocTypes remain in their current location until their module move is covered by migration and compatibility tests. Do not rename/move existing DocTypes as part of scaffolding.

## 4. Five logical layers

1. **Experience:** Frappe Desk, Frappe Web Portal and branded EGID website, using Frappe's native UI and supported frontend components.
2. **Domain modules:** CRM, Assets, Brokerage, Services, Projects, Finance, Compliance and Operations.
3. **Shared platform:** identity, RBAC, workflow, audit, documents, notifications, bilingual dictionary and integration adapters.
4. **AI orchestration:** Agent Runtime, scoped tools, evidence, queues and human review; agents advise and draft, humans approve.
5. **Persistence/integrations:** MariaDB is the transactional store for the Frappe implementation in this branch; external legacy preview ownership remains outside this runtime until approved cutover. External integrations stay behind server-side adapters. GIS/PostGIS remains deferred and must not block core delivery.

## 5. Experience and product rules

- Product identity: **EGID / بوابة مصر للتنمية الصناعية**.
- Tagline: **المنظومة الموحدة / من الفرصة إلى التشغيل — منظومة واحدة**.
- Arabic and English are first-class; RTL/LTR must be tested at Desk, Portal, forms, reports and A4 exports.
- EGID remains a controlled industrial brokerage and lifecycle platform, not an open self-service listings marketplace.
- Assets and external providers are reviewed before publication.
- Customers see only authorized portal journeys; staff-only Desk routes remain inaccessible to customer roles.
- No general unrestricted customer file uploads; documents follow explicit type, size, ownership, review and retention rules.
- AI outputs are drafts/evidence. No agent may independently publish assets, accept offers, approve payments, alter commissions or send final customer decisions.

## 6. Module implementation sequence

**F0 — Foundation:** Frappe v16 compatibility, app installation, site configuration, roles, bilingual shell, workspaces, audit conventions, backup/restore and test harness.

**F1 — Identity and CRM:** organizations, contacts, customer profiles, inquiries, assignments and ownership rules.

**F2 — Industrial Assets:** complete asset fields, evidence/document controls, verification, publication gate and public catalogue.

**F3 — Brokerage:** mandates, matching, viewings, offers, negotiation stages, deals and commission ledger.

**F4 — Services and Experts:** service catalogue, consultation bookings, vetted expert profiles and assignments.

**F5 — Projects and Compliance:** feasibility, project lifecycle, engineering, licensing/approvals and milestones.

**F6 — Finance and Operations:** manual payment verification, financial records, procurement, labor, logistics and operations.

**F7 — Governance and Intelligence:** audit, bilingual dictionaries, market intelligence, AI supervision and human review.

**F8 — Portals and acceptance:** customer/expert portals, Arabic/English responsive tests, security tests, performance tests and operational rehearsal.

## 7. Release gates

A module is not "complete" merely because its directory, DocType JSON or API file exists. Each module must pass:

- Frappe v16 install/migrate on a disposable Bench site.
- MariaDB-backed DocType and controller tests.
- Role/permission tests, including negative cross-customer and cross-staff access.
- Workflow and audit tests.
- Desk and Portal browser E2E tests.
- Arabic/English and RTL/LTR tests.
- Performance measurements under a documented data volume and concurrency profile.
- Backup/restore and migration rehearsal for stateful changes.

Repository CI includes disposable Frappe v16 Bench/MariaDB installation, migration, app tests and browser acceptance for the implemented slice. This does not certify a persistent staging or production service, full module completion, performance, backup/restore or operational readiness. GitHub Pages is not a Frappe runtime.

## 8. Non-goals and protected boundaries

- Do not modify EGID1.
- Do not merge this branch into main without release-gate acceptance.
- Do not mutate Supabase production or perform a live data cutover under this ADR.
- Do not add React as a parallel frontend or administration application during the current architecture phase.
- Do not activate GIS/PostGIS as a prerequisite for the core modules.
- Do not put secrets or private runtime credentials in Git or browser code.

## 9. Acceptance criteria for this architecture change

- The module registry and folder scaffold are consistent and testable.
- Any legacy preview ownership outside this branch remains unchanged until an owner-approved domain cutover; the historical source is isolated on `archive/react-supabase-original`.
- Frappe v16 is identified as the target primary Desk/Portal shell.
- Existing DocType names and API contracts remain stable; no production data migration or external preview cutover occurs in this cleanup.
- Disposable Bench/MariaDB runtime and browser acceptance are covered by CI for the implemented slice; persistent staging, load/performance, backup/restore and production readiness remain unclaimed.
