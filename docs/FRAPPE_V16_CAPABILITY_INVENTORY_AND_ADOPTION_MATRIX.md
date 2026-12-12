# EGID Frappe v16 Capability Inventory and Adoption Matrix

**Date:** 12 December 2026  
**Scope:** `EGID0` / `EGID-UNIFIED-FRAPPE-CORE` only  
**Architecture decision:** Frappe Framework v16 native Desk + Web Portal; React excluded from current target delivery.  
**Status note:** This is an implementation inventory and adoption plan, not a claim that every listed application is installed or every EGID module is complete.

## 1. Architecture baseline

- Frappe Framework v16 is the application shell, identity/permission system, workflow engine, API layer, job scheduler and native staff UI.
- Frappe Web Portal is the intended customer/expert interface.
- MariaDB is the target transactional system of record after domain-by-domain cutover and acceptance.
- No parallel canonical writes, dual-write or unsupervised synchronization.
- Existing React/Supabase preview is legacy reference material during migration. No new EGID product features should be implemented in React.
- Do not remove the legacy preview or switch its data path until Frappe Portal parity, migration reconciliation, permission tests and rollback gates pass.
- GIS/PostGIS remains deferred and must not block core delivery.

## 2. Frappe native capabilities to adopt before custom development

| Capability | Native Frappe building block | EGID adoption |
|---|---|---|
| Identity and access | Users, Roles, Role Permissions, User Permissions, permission hooks | Central RBAC; customer isolation; staff/agent scopes |
| Domain records | DocTypes, child tables, Link fields, controllers | EGID customer, asset, mandate, deal, project and service records |
| Business lifecycle | Workflow, document states, server validation | Approval gates for offers, publication, commissions and payments |
| Work allocation | Assignment Rules, ToDo, assignment notifications | Assignments by department, officer, agent and supervisor |
| Relationship timeline | Communication, comments, activities and CRM interactions | Unified client interaction history; verify exact CRM timeline coverage in runtime |
| Calendar | Event, calendar views, reminders and notifications | Meetings, inspections, consultations and follow-up appointments |
| Messaging | Email Account, Email Queue, Notification, Communication | Official communications with audit and approval controls |
| Automation | Hooks, scheduler events, background jobs, queues | Reminders, escalations, periodic reports and reconciliation jobs |
| Audit | Version tracking, document timeline, Activity Log and access controls | Audit evidence, actor/time/action and sensitive-change review |
| Reporting | Query Reports, Script Reports, Report Builder, dashboards | Operational, management and executive reporting |
| Print/export | Print Formats, PDF and spreadsheet export | Bilingual A4 reports and client/project documents |
| Localization | Translation framework, language settings, number/date formatting | Arabic/English, RTL/LTR, EGID terminology dictionary |
| API/integration | Whitelisted methods, REST resources, webhooks and server-side adapters | Controlled external integrations; no browser-side secrets |
| Web experience | Website, Web Forms, Portal and portal roles | Customer and expert journeys; verified public asset catalogue |
| Operations | Background workers, scheduler, cache, file storage and backups | Monitored and recoverable production operations |

Native availability is not equivalent to EGID acceptance: every capability still requires version-specific tests, permissions and end-to-end workflow validation.

## 3. Official Frappe applications — adoption assessment

| Application | Version line to evaluate | EGID responsibility | Adoption decision |
|---|---|---|---|
| Frappe Framework | v16 | Platform foundation, Desk, Portal, permissions, workflow, APIs | Required; primary shell |
| Frappe CRM | `version-16` | Leads, organizations, contacts, deals and sales activity | Required; integrate and extend for industrial relationship management |
| ERPNext | v16 | Accounts, invoicing, payments, procurement, stock, manufacturing and project/financial records | Required where EGID needs ERP-grade transactions; avoid duplicating CRM records |
| Frappe HRMS | v16 | Employee records, attendance, leave and payroll | Adopt when internal HR/payroll scope is activated |
| Frappe Insights | v3 | Analytics and dashboards | Adopt for management intelligence after source data and KPIs are stable |
| Frappe Helpdesk | `version-16` | Customer support, ticket queues and service follow-up | Evaluate for support cases; integrate with EGID service requests without duplicate customer identities |
| Frappe Learning | `version-16` | Internal learning and training | Optional; not a core launch dependency |
| Payments | v16-compatible branch | Payment gateway adapters | Optional; EGID's manual transfer-reference review remains authoritative until a gateway is explicitly approved |

**Compatibility rule:** pin each app to the branch matching Frappe v16. Do not use an app's `main` or `develop` branch by assumption. The official support matrix identifies CRM and Helpdesk `version-16` as stable against Framework/ERPNext v16; verify exact release tags, dependencies and install behavior in the disposable Bench before adoption.

## 4. EGID domain inventory — current repository evidence

### Implemented first vertical slice (not production complete)

- `EGID Industrial Asset` and `EGID Asset Inquiry` DocTypes.
- Asset validation, authenticated inquiry creation, verification/publication gates and a restricted review queue.
- Public catalogue projection restricted to verified and published assets.
- Frappe context and health APIs.
- EGID roles provisioned idempotently.
- Internal EGID AI Operations Desk page and bridge to the separate Agent Runtime.
- Brokerage DocTypes exist for case, mandate, viewing, offer, deal, commission and payment receipt.
- Brokerage API methods and static contract tests exist for the core lifecycle and commission controls.

### Present but not runtime-accepted

- CRM integration test file checks CRM installation, key DocTypes/fields and lead validation.
- CI workflow requests CRM from the `version-16` branch.
- CRM installation and tests are not accepted until the disposable Frappe v16/MariaDB workflow completes successfully.

### Scaffolding only — do not mark complete

The following module directories and module labels are architectural scaffolding unless their DocTypes, controllers, permissions, workflows, reports, UI and runtime tests are all present:

- EGID CRM
- EGID Services
- EGID Projects
- EGID Finance
- EGID Compliance
- EGID Operations
- EGID Governance

The module directory or README alone is not evidence of a working module.

## 5. EGID-specific extensions that remain necessary

| EGID capability | Reuse first | Custom EGID work still required |
|---|---|---|
| Industrial real-estate inventory | DocTypes, files, workflow, portal | Industrial property schema, evidence, verification and publication gate |
| Brokerage lifecycle | CRM lead/deal, assignments, workflow | Mandates, industrial viewings, offers, negotiations, commission snapshots and receipts |
| Relationship intelligence | CRM timeline, calendar, assignments, notifications | Occasion registry, consent, relationship owner, follow-up quality and escalation rules |
| Services and consultations | CRM, Events, ToDo, Web Forms | Service catalogue, consultation pricing, booking confirmation and expert vetting |
| Projects and feasibility | ERPNext Projects, tasks, accounting | Industrial project lifecycle, feasibility stages, licensing and milestone governance |
| Finance and commissions | ERPNext accounting, invoices and payment records | EGID commission basis/snapshots, manual evidence review, segregation of duties and settlement workflow |
| Compliance | Workflow, documents, assignments and audit | License/approval case tracking and controlled legal/accounting/tax evidence |
| Procurement and operations | ERPNext buying/stock, HRMS, projects | EGID service responsibility, external provider and industrial operating workflows |
| Performance and audit | Reports, dashboards, Version and Activity Log | EGID KPIs, independent review, exception detection and correction tracking |
| AI Operations | Frappe APIs, queues, permissions and audit | Scoped agents, evidence records, internal-only suggestions and mandatory human approval |

## 6. Delivery sequence and gates

1. **F0 — Runtime foundation:** install EGID Core and CRM in disposable Frappe v16 + MariaDB; migrate; run EGID and CRM tests; verify roles and health.
2. **F1 — CRM and relationship management:** customer/organization/contact identity, assignment, interaction history, appointments, follow-ups, consent and occasion review.
3. **F2 — Industrial assets:** complete asset schema, document evidence, verification, publication and portal catalogue.
4. **F3 — Brokerage:** case qualification, mandate, viewing, offer, negotiation, deal, commission and receipt lifecycle.
5. **F4 — Services and experts:** catalogue, consultation, expert application, vetting and assignments.
6. **F5 — Projects and compliance:** feasibility, engineering, licenses, approvals, milestones and controlled documentation.
7. **F6 — Finance and operations:** ERPNext integration, payment review, invoices, procurement, workforce and logistics.
8. **F7 — Governance and intelligence:** audit, KPIs, reports, AI agent supervision, alerts and quality improvement.
9. **F8 — Portal and release acceptance:** bilingual RTL/LTR customer/expert portals, mobile/browser E2E, security, performance, backup/restore and operational rehearsal.

Each gate requires MariaDB-backed tests, negative permission tests, workflow/audit tests and browser E2E tests. No domain is complete on static checks alone.

## 7. Current CI issue and corrective action

The previous Frappe runtime run reached the official Frappe v16 image successfully, installed the EGID Python package, then failed while Bench installed CRM because the container did not have the `yarn` executable:

`FileNotFoundError: [Errno 2] No such file or directory: 'yarn'`

The runtime workflow was amended to install and verify Yarn Classic 1.22.22 in the disposable container before `bench get-app`. The follow-up runtime run must prove this correction and continue through CRM installation, site migration, EGID tests, CRM tests and the smoke check. No runtime pass is claimed until all steps finish green.

## 8. React retirement rule

React is not part of the current target implementation. Keep the existing React/Vite/Supabase preview only as a legacy reference while equivalent Frappe Desk/Portal journeys are built and accepted. Remove its build/dependencies and retire its write path only after:
- Frappe Portal/Desk parity is accepted;
- each domain's data ownership and migration is reconciled;
- cross-customer and role-boundary tests pass;
- rollback and operational recovery are proven;
- the legacy preview is no longer needed for reference.

## 9. Protected boundaries

- EGID1 remains untouched.
- `main` remains untouched.
- No live Supabase schema/data migration or production switch is performed by this inventory.
- No secrets or customer data are committed.
- No React product features are added during the Frappe-native delivery phase.
