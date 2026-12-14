# Frappe v16 Reverse Engineering and EGID Domain Design

**Date:** 12 December 2026  
**Repository:** `ktg2f7f8f5-boop/EGID0`  
**Branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Scope:** Source-level reverse engineering of Frappe Framework v16, Frappe CRM v16 and ERPNext v16, reconciled against the current EGID Frappe app.  
**Status:** Engineering findings and target design. Runtime/browser acceptance remains separately gated.

## 1. Executive conclusion

Frappe is not merely a collection of related applications. It is a metadata-driven application platform with a shared document model, lifecycle hooks, permissions, workflow engine, APIs, background workers, scheduler, realtime layer and native Desk/Portal surfaces. CRM and ERPNext are applications built on those shared contracts.

The correct EGID approach is therefore a **Frappe modular monolith**:
- use Frappe primitives for identity, records, validation, permissions, workflows, assignment, timeline, notifications, files, reports and APIs;
- use CRM for relationship and sales activity;
- use ERPNext for accounting and financial posting, purchasing, stock and project/task capabilities where needed;
- add EGID DocTypes only for industrial-domain concepts that the standard apps do not represent;
- connect these records with Link fields and server-side domain services rather than creating parallel customer, invoice, payment or project ledgers.

React is not required for this architecture. Frappe does use Node.js for asset builds and Socket.IO, but that does not make React part of the application model. A separately maintained React application would create another presentation and integration surface without adding a necessary business capability to the current target.

## 2. Evidence and limits

This review used:
1. Frappe Framework source on the `version-16` branch: document lifecycle, workflow engine, permissions, DocType metadata and process architecture.
2. Frappe CRM source on `version-16`: CRM Lead, CRM Deal, CRM Organization, CRM Task and CRM Call Log.
3. ERPNext source on `version-16`: Sales Invoice, Payment Entry, Project and Task.
4. Official Frappe documentation for DocTypes, permissions, architecture, background jobs and CRM operation.
5. EGID0 branch files, DocType JSON, controllers, APIs, tests and current architecture/readiness records.

**Limit:** this is source-level reverse engineering plus repository inspection. It is not a claim that a deployed EGID Frappe site, production-like Desk/Portal session, live database or complete browser journey has been observed. The disposable CI site is a test environment, not production.

## 3. The actual Frappe operating model

### 3.1 Bench, site and installed applications

- A **Bench** is the managed runtime containing Frappe and installed apps, Python environment, Node dependencies, build assets, Redis configuration and process definitions.
- A **Site** is an individual Frappe tenant/site with its own site configuration and database.
- Applications such as ERPNext, CRM and EGID are installed into a Bench and then installed/migrated on a Site.
- The site uses shared Frappe metadata, document APIs, identity, permission checks, workflow, background jobs and UI conventions.

The runtime is more than a web server. The standard process model includes the web server, Socket.IO, scheduler, Redis services for cache/queue/realtime, and background workers. Node.js is part of this supporting runtime for Socket.IO and asset compilation; it is not evidence that React is needed.

### 3.2 DocType is the core application unit

A DocType is more than a database table or form. Its metadata defines:
- fields, field types, required/read-only/unique behavior and naming;
- Link relationships and child tables;
- permissions and permission levels;
- list/form presentation and document behavior;
- controller class and lifecycle hooks.

Frappe's ORM maps DocTypes to database records (normally `tab<DocType>`) and document objects. The framework supplies standard list/form views, search, filters, reports, links, attachments, comments, version history and APIs according to metadata and installed capabilities.

**EGID rule:** before creating a custom DocType, first identify the closest native DocType and determine whether EGID needs an extension, a linked domain record or a genuinely new entity.

### 3.3 Document lifecycle — the most important execution contract

The v16 `Document.insert()` path performs, in order, the important operations below:
1. set defaults, user/timestamps and docstatus;
2. check create permission and link validity;
3. call `before_insert`;
4. assign the document name;
5. run pre-save hooks including `before_validate`, `validate` and `before_save`;
6. validate mandatory/field/link rules and write the parent and child rows;
7. call `after_insert`;
8. run post-save methods such as `on_update` and `on_change`, notifications and version handling.

For existing documents, `save()` checks write permission, latest-version/locking constraints, links and validations before updating, then runs post-save methods. Submit and cancel use separate lifecycle hooks and docstatus transitions.

**Important naming consequence:** `before_insert` runs before Frappe assigns the final autoname. A required business reference derived from the generated document name must be populated after naming, such as in `before_validate`/validation, or through a carefully designed naming method. A `title_field` declaration alone is not a guarantee that the field is automatically populated.

**EGID finding:** the current receipt controller now defaults `receipt_reference` from `name`. The same server-side naming audit is still required for other mandatory references such as mandate, viewing, offer, deal and commission references. Do not rely only on browser forms to fill required identifiers.

### 3.4 Workflow is a first-class framework feature

Frappe Workflow defines:
- the workflow state field and allowed states;
- transitions and action labels;
- roles allowed to perform each transition;
- optional transition conditions;
- state-specific docstatus behavior;
- approval access and self-approval controls;
- synchronous transition tasks and asynchronous tasks.

The framework applies the transition, saves/submits/cancels according to the configured docstatus, and adds a workflow comment. Synchronous transition tasks execute in the same transaction; asynchronous tasks are enqueued after commit.

**EGID design rule:** use native Workflow for staff-visible lifecycle transitions and approvals. Keep controller validation for domain invariants (matching case/asset/client, amount limits, evidence requirements, accepted-offer rules). Avoid hand-maintained status transition maps and broad request flags when native Workflow can express the transition and role policy.

A custom service may still orchestrate a multi-document business action, but it must be idempotent, permission-checked, transaction-safe and covered by integration tests.

### 3.5 Permissions are layered and server-enforced

Frappe combines role permissions, document-level checks, owner conditions, User Permissions, sharing, child-table access and permission levels. Version 16 also supports custom permission types for action-specific checks, provided the app enforces those checks in code.

**Verified API correction:** Frappe v16 exposes `frappe.get_roles(user)`; the inspected framework source does not expose `frappe.has_role()`. EGID's use of `frappe.has_role()` caused the latest runtime test to fail and was replaced in the brokerage API, commission controller and receipt controller with membership checks against `frappe.get_roles()`. The test mock was updated to mock the actual framework API. This correction still requires a fresh green runtime run.

## 4. What CRM actually contributes

Frappe CRM is the relationship and sales-engagement layer, not the industrial transaction ledger.

- **CRM Lead:** captures an unqualified prospect, validates/normalizes identity fields, tracks status and loss reasons, supports assignment and SLA behavior, and can be converted.
- **CRM Deal:** represents a qualified commercial opportunity and carries organization/contact relationships, value/forecasting fields, status history, SLA and owner/assignment behavior.
- **CRM Organization and Contact:** provide the business/person identity graph and allow multiple contacts and deals to be related to the same organization.
- **CRM Task, CRM Call Log, Notes and Communication:** capture follow-ups and interactions in the relationship history.
- CRM controllers demonstrate the framework pattern: `before_insert` enrichment, `before_validate` SLA setup, `validate` business rules and status logs, `after_insert` assignment and background enrichment.

### EGID adoption

Use CRM's Lead, Deal, Organization, Contact, Task and interaction records wherever their semantics fit. Add EGID-specific fields or linked DocTypes for industrial sector, client classification, relationship owner, consent/communication windows, investor intent and industrial requirements.

Keep **EGID Brokerage Case** as the operational industrial-brokerage case: it captures a specific asset/request and its controlled transaction lifecycle. Link it to CRM records rather than creating a second organization/contact database. A CRM Deal may relate to multiple EGID cases when one broader client opportunity involves several assets or requirements; the exact cardinality must be confirmed in the field map.

## 5. What ERPNext actually contributes

### 5.1 Accounting and receivables

ERPNext's Sales Invoice is a submitted accounting document, not just an invoice-number field. Its controller validates accounts, taxes, currency, party/project links and references. On submit it performs accounting/status updates and creates ledger effects according to the transaction.

Payment Entry is the payment/allocation document. Its validation checks payment type, party/account details, transaction references, duplicate entries, allocated amounts and referenced invoices. On submit it creates GL entries and updates invoice outstanding balances; cancellation reverses the corresponding effects.

### EGID adoption for commissions

- EGID Brokerage Commission remains the domain record that snapshots the approved mandate basis, calculation base, rate/fixed amount, currency, payer and calculation policy.
- Replace a free-text invoice reference with a Link to the ERPNext Sales Invoice once the finance integration is implemented.
- Preserve EGID's manual bank-transfer reference and evidence review in an EGID payment-verification/evidence record.
- After a human finance approval, create/submit an ERPNext Payment Entry allocated to the Sales Invoice.
- Derive paid/partially-paid/outstanding state from ERPNext invoice/payment data, with reconciliation tests.
- Keep the EGID evidence record append-only and linked to the ERPNext Payment Entry; do not maintain a second independent financial ledger that can disagree with the General Ledger.

A custom EGID receipt may remain useful as a controlled evidence/review artifact. It must not become a second source of truth for cash, outstanding balances or accounting entries.

### 5.2 Projects and work execution

ERPNext Project and Task already provide project records, task hierarchies, dates, progress, dependencies and project linkage. EGID should extend this with industrial feasibility, licensing, engineering packages, investor milestones and service-responsibility assignments, rather than recreate a generic task/project engine.

## 6. EGID repository findings

### 6.1 Implemented versus scaffolded

The repository contains an implemented first slice for industrial assets and inquiries, plus brokerage DocTypes/controllers/API code. The module READMEs for EGID CRM, Finance, Projects, Services, Operations, Governance and Compliance explicitly describe those modules as scaffolds. Their directories do not prove that their business functions are implemented.

### 6.2 Brokerage code review findings

1. The brokerage API currently performs transitions through custom Python methods and an `egid_brokerage_workflow_action` flag. This duplicates part of Frappe's native Workflow engine and should be progressively replaced by native Workflow definitions plus controller invariants.
2. `approve_mandate` currently restricts approval to System Manager, but a complete approval policy should define approver roles, separation of duties and self-approval behavior in native Workflow.
3. `complete_deal` updates the deal, mandate and case as a multi-document operation. It needs explicit idempotency, concurrency protection and an end-to-end rollback test.
4. Offer acceptance currently checks for an existing accepted offer in application logic. A concurrent acceptance test and database-level protection/locking strategy are required to prevent two simultaneous accepted offers for one case.
5. Commission snapshots currently support Percentage and Fixed. A separate-agreement mandate must not be silently calculated; it requires a documented amount and human approval path.
6. The commission's invoice reference is currently free text and the custom receipt updates commission status independently of ERPNext's accounting ledger. This is acceptable only as a temporary isolated prototype; it is not the final accounting integration.
7. The generated-reference audit must cover every required identifier. The receipt reference fix is not evidence that mandate, viewing, offer, deal and commission references are fully handled.
8. Brokerage workflow tests must exercise real Frappe documents and transactions, not only mocked API calls or static contract tests.

## 7. Target responsibility map

| Business capability | Canonical owner | EGID-specific layer |
|---|---|---|
| Login, roles, sessions, permissions | Frappe Framework | EGID roles, permission fixtures and portal policy |
| Lead/contact/organization history | Frappe CRM + standard Contact | Industrial relationship fields, consent and client-care rules |
| General sales opportunity | Frappe CRM Deal | EGID linkage and industrial qualification |
| Asset and publication | EGID Assets | Verification evidence, technical/legal fields and controlled catalogue |
| Brokerage transaction | EGID Brokerage | Case, mandate, viewing, offer versions, negotiation, accepted offer and deal |
| Commission calculation | EGID Brokerage | Immutable mandate snapshot, payer and calculation evidence |
| Invoice and receivable | ERPNext Accounts | Commission-to-Sales-Invoice mapping |
| Payment and General Ledger | ERPNext Accounts | Manual evidence review and approval before Payment Entry |
| Project/task execution | ERPNext Project/Task | Feasibility, permits, engineering and industrial milestones |
| Service and expert engagement | EGID Services + CRM/ERPNext primitives | Catalogue, vetting, consultation and assignment |
| Audit/automation/reporting | Frappe Framework + ERPNext | EGID review policies, KPIs and internal AI supervision |

## 8. Required implementation order

1. **F0 — framework correctness:** close the `frappe.get_roles()` correction with runtime tests; audit all EGID Python code for APIs not present in Frappe v16; verify naming, transactions, migrations and smoke checks.
2. **F1 — CRM identity integration:** map Lead/Deal/Organization/Contact to EGID inquiry and brokerage records; eliminate duplicate party identities; test ownership, assignment, timeline and SLA.
3. **F2 — native workflow adoption:** create version-controlled Workflow fixtures for asset review/publication, mandate approval, viewings, offers, deal completion, commission invoice review and payment verification.
4. **F3 — brokerage integrity:** add server-generated references, offer version/concurrency controls, idempotent deal completion, immutable commission snapshots and complete lifecycle tests.
5. **F4 — ERPNext financial integration:** create Sales Invoice and Payment Entry through controlled server-side services; verify GL, outstanding, partial settlement, full settlement, cancellation and reconciliation.
6. **F5 — project/services reuse:** adopt ERPNext Project/Task and CRM Tasks/Events/Communication before adding EGID-specific extensions.
7. **F6 — Desk/Portal experience:** build role-based workspaces, list/form views, portal journeys, bilingual labels, reports and print formats on the same Frappe data model.
8. **F7 — release acceptance:** browser E2E, cross-role negative tests, concurrency tests, backup/restore, performance and migration rehearsal.

## 9. Acceptance criteria

- Clean Bench installation and site migration on the pinned Frappe v16 release.
- All EGID and CRM tests pass against MariaDB, with no mocks replacing framework APIs that do not exist.
- Every business state transition is role-authorized, auditable and tested for invalid transitions.
- Multi-document actions are atomic, idempotent and concurrency-safe.
- CRM identities are reused; no duplicate customer/contact/organization master data is created.
- Commission invoices and receipts reconcile to ERPNext Sales Invoice, Payment Entry and GL.
- Customer/Expert Portal cannot access Desk-only routes or another customer's records.
- Desk and Portal browser tests pass in Arabic/English, RTL/LTR and mobile/desktop layouts.
- Backup/restore and domain migration rehearsals pass before any production cutover.

## 10. Primary source register

### Frappe Framework v16
- [DocType concepts](https://docs.frappe.io/framework/user/en/basics/doctypes)
- [Architecture](https://docs.frappe.io/framework/user/en/basics/architecture)
- [Permissions](https://docs.frappe.io/framework/user/en/basics/users-and-permissions)
- [Custom Permission Types (v16+)](https://docs.frappe.io/framework/permission-types)
- [Background Jobs](https://docs.frappe.io/framework/user/en/api/background_jobs)
- [Document lifecycle source](https://github.com/frappe/frappe/blob/version-16/frappe/model/document.py)
- [Workflow engine source](https://github.com/frappe/frappe/blob/version-16/frappe/model/workflow.py)
- [Permission engine source](https://github.com/frappe/frappe/blob/version-16/frappe/permissions.py)

### Frappe CRM v16
- [CRM first steps](https://docs.frappe.io/crm/setup-guide/your-first-steps-with-frappe-crm)
- [Lead and Deal management](https://frappe.io/crm/lead-deal-management)
- [CRM Deal controller](https://github.com/frappe/crm/blob/version-16/crm/fcrm/doctype/crm_deal/crm_deal.py)
- [CRM Lead controller](https://github.com/frappe/crm/blob/version-16/crm/fcrm/doctype/crm_lead/crm_lead.py)

### ERPNext v16
- [Sales Invoice controller](https://github.com/frappe/erpnext/blob/version-16/erpnext/accounts/doctype/sales_invoice/sales_invoice.py)
- [Payment Entry controller](https://github.com/frappe/erpnext/blob/version-16/erpnext/accounts/doctype/payment_entry/payment_entry.py)
- [Project controller](https://github.com/frappe/erpnext/blob/version-16/erpnext/projects/doctype/project/project.py)
- [Task controller](https://github.com/frappe/erpnext/blob/version-16/erpnext/projects/doctype/task/task.py)

---

**Decision:** keep Frappe v16 as the sole primary application framework. Reuse CRM and ERPNext as intended, extend only where EGID has genuine industrial-domain requirements, and do not add React as a parallel product layer during this delivery phase.
