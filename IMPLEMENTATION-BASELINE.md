# EGID — Implementation Baseline

**Approved target:** Frappe-first modular monolith.  
**Runtime baseline:** Frappe Framework v16, ERPNext v16, Frappe CRM v16, MariaDB 11.8.  
**Custom application:** `frappe_app/egid_core`.

## 1. Platform model
EGID is an integrated industrial brokerage and lifecycle-management platform. EGID controls intake, verification, matching, assignments, visits, negotiation tracking, deal progression and commission records. No unrestricted self-service marketplace.

## 2. Initial business scope
- Industrial assets: land, factories, warehouses and workshops.
- Owners and authorized representatives, client inquiries and qualification.
- EGID-controlled verification and publication.
- Brokerage mandates, assignments, visits, offers, negotiations and deals.
- Service requests, experts, feasibility, licensing, engineering and projects as bounded modules.
- Fees, commissions, payment evidence and settlement review under role separation.

## 3. Application architecture
Use a Frappe modular monolith. Frappe owns identity/session handling, server authorization, DocTypes, workflows, APIs, background jobs, audit conventions and portal delivery.

| Layer | Responsibility |
|---|---|
| Experience | Frappe Desk for staff/admin; Frappe Web Portal for clients/approved experts |
| Domain modules | CRM, industrial assets, brokerage, services, projects, finance, compliance, operations |
| Shared platform | Identity, RBAC, localization, workflow, audit, documents, notifications |
| AI orchestration | Optional isolated review/supervision sidecar; drafts and recommendations require human approval |
| Persistence | MariaDB 11.8 as the transactional system of record |

Use ERPNext for adopted ERP/project/accounting capabilities and Frappe CRM for leads, deals, contacts, organizations and follow-ups. Add EGID DocTypes only for EGID-specific concepts. Modules communicate through documented application interfaces and stable references, not unrestricted cross-module table manipulation.

## 4. Industrial asset and brokerage lifecycle
1. Owner/representative intake.
2. Identity and authority verification.
3. Asset record creation and validation.
4. EGID review and publication approval.
5. Client inquiry and qualification.
6. Brokerage assignment.
7. Visit scheduling and outcome.
8. Negotiation and offer history.
9. Deal completion or closure.
10. Commission and settlement tracking.

Every consequential state transition records actor, timestamp, decision and reason.

## 5. Unified project lifecycle
Link client/company, opportunity, asset, feasibility, licensing, engineering, construction, equipment, suppliers, workforce and operations through governed DocTypes and stable IDs. A unified project view must not imply unrestricted data access between modules.

## 6. Roles and access
Support anonymous visitor, authenticated client, owner/representative, expert/service provider, brokerage, verification, project, finance, auditor, owner and platform administrator roles. Enforce least privilege and record-level ownership on the server. Administrator is a break-glass framework identity and must be separately audited; application hooks do not override Frappe's Administrator bypass.

## 7. Localization and documents
Arabic and English are first-class. RTL/LTR applies to Desk, Portal, forms, reports and A4 exports. Preserve source text and distinguish translations from user-entered values.

## 8. Legacy separation and data ownership
- Frappe/MariaDB is the sole active business system of record.
- React/Vite/Supabase source, client code, migrations and historical bundles are preserved only on `archive/react-supabase-original`.
- They are not part of the active Frappe tree, dependencies, build, import, deployment or data-write path.
- Do not dual-write or apply archived SQL migrations.
- Any future data migration must have inventory, field mapping, stable-ID mapping, rehearsal, reconciliation, permission tests, rollback plan and explicit owner acceptance.
- Synthetic data only in tests.

## 9. GIS boundary
Industrial maps, plot/block identifiers, coordinate provenance and spatial search remain product requirements. The storage/query implementation must be explicitly reconciled with the accepted MariaDB baseline. Do not claim PostGIS is installed in the Frappe/MariaDB runtime or introduce a second database implicitly. Record a separate architecture decision before choosing MariaDB spatial types or an isolated spatial service.

## 10. Security and operations
Secrets belong in private runtime configuration or a secret manager. Enforce server-side authorization, parameterized database access, private storage, rate limits, audit logging, separate environments and backup/restore tests. AI agents use scoped tools and cannot independently publish assets, approve payments, sign contracts or send final official decisions.

## 11. Release gates
Frappe v16 installation/migration, DocType/controller/workflow tests, customer ownership isolation, Desk/Portal Arabic-English acceptance, browser E2E, backup/restore, security review and integrated staging sign-off are required before production.
