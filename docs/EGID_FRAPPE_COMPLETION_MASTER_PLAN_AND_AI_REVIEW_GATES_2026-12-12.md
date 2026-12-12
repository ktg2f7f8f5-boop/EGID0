# EGID Frappe Completion Master Plan and Independent AI Review Gates

**Date:** 12 December 2026  
**Canonical repository:** `ktg2f7f8f5-boop/EGID0`  
**Execution branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Architecture:** Frappe Framework v16 + Frappe CRM v16 + ERPNext v16 + EGID domain app  
**Status:** Controlled implementation plan; not a production-readiness declaration.

## 1. Purpose

Combine:
- reverse engineering of the actual Frappe v16 document, workflow, permission and runtime contracts;
- source-level study of Frappe CRM v16 and ERPNext v16;
- EGID's industrial business model and required operating lifecycle;
- prior independent Codex review evidence from GitHub PR #57;
- test-driven implementation and explicit release gates.

The purpose is not to accumulate recommendations. It is to convert the findings into one ordered build plan with traceable code changes, tests, independent reviews and acceptance evidence.

## 2. Fixed architecture and repository boundaries

### Architecture
- Frappe v16 is the only primary application framework.
- Frappe Desk is the internal staff and administration workbench.
- Frappe Web Portal is the customer/expert-facing portal.
- Frappe CRM owns relationship management, organizations, contacts, leads, deals and interaction history where standard semantics fit.
- ERPNext owns accounting documents, receivables, payments/GL, procurement and generic project/task capabilities where required.
- EGID owns industrial-domain records and rules that do not exist in the standard apps: verified industrial assets, brokerage cases, mandates, viewings, offer versions, accepted offers, industrial deal orchestration, commission calculation evidence, consultation-specific workflows and EGID service/operating policies.
- No React application is introduced as a parallel product layer during this delivery phase. No second source of truth or dual-write.
- Supabase production data/schema is not changed as part of this Frappe completion track. PostGIS/GIS and external hosting/domain setup remain deferred and must not block the core.

### Repository boundaries
- Execute only on `EGID-UNIFIED-FRAPPE-CORE` in `EGID0`.
- Preserve `EGID1`, `main`, production data and the existing Pages preview.
- No merge, production deployment, live customer-data import or external cutover before all release gates pass.
- Keep test fixtures synthetic, explicitly marked and isolated from live catalogues.

## 3. External reviewer evidence and limits

### Codex — verified availability and prior findings

GitHub PR #57 contains a Codex review integration receipt from `chatgpt-codex-connector[bot]`. This confirms that Codex review is configured for that repository's pull requests. The review activity inspected in PR #57 is against earlier commits on branch `codex/egid-core-frappe-mariadb` (not the current `EGID-UNIFIED-FRAPPE-CORE` branch). It is useful independent evidence, but it is **not** a current-head approval.

The prior Codex findings included:
1. Organization/tenant isolation must be enforced both in list queries and direct-document permission checks; role-only access is insufficient.
2. Synthetic demo experts must never appear as verified live providers when a real catalogue is empty or errors.
3. Internal notes/assessments must be protected with field-level permission levels, not merely hidden in the UI.
4. State-changing whitelisted APIs must be restricted to POST and tested with session/CSRF behavior.
5. Runtime tests must exercise actual membership-scoped records, not stale SQL-string assertions or mocks alone.
6. The Frappe compatibility matrix and CI target-branch filters must be checked; static success is not runtime acceptance.
7. The portal backend selection and Frappe adapter were not fully connected on the reviewed historical PR head. The current Frappe-first delivery decision supersedes the old recommendation to keep a React portal as the product UI.

Reference: [PR #57](https://github.com/ktg2f7f8f5-boop/EGID0/pull/57). The PR is historical review evidence only; its head/base and findings must not be confused with the current branch.

### Grok — connection status

No Grok/xAI connector or authorized Grok review endpoint is currently available in the connected tools for this execution. Therefore no Grok review has been run and no Grok opinion is claimed. If an authorized Grok integration becomes available, it can be used as a second independent reviewer; it must receive the exact commit SHA and the same evidence package as Codex.

### Reviewer operating contract

For each major milestone:
- provide the reviewer the exact repository, branch, commit SHA, scope and explicit no-merge/no-deploy boundary;
- request prioritized findings with file paths, line numbers, exploit/failure scenario, severity, and reproducible tests;
- separate verified defects from assumptions and suggestions;
- record every finding in a tracked issue or review log;
- fix only confirmed, relevant findings on the execution branch;
- rerun the relevant tests and ask for re-review of the exact remediation commit;
- never treat an automated review receipt or 👍 as proof that the full platform is secure or complete.

Codex should be invoked through the repository's configured GitHub PR review mechanism only when a review PR is deliberately prepared against the correct target and deployment side effects are controlled. Do not reuse PR #57 to imply review of this branch. Do not create a PR merely to trigger a reviewer if that would trigger Pages or another deployment workflow.

## 4. Target system model

### Canonical identity graph
- CRM Organization and Contact (or the canonical standard party records) are the relationship identity source.
- EGID client/investor profile extends the canonical identity rather than creating a parallel company/contact master.
- User-to-organization membership is explicit, active/inactive, administratively assigned and checked on both list and direct document reads/writes.
- Every customer-owned request, project and brokerage record has an unambiguous organization/client relationship or a controlled Operations review state.
- Never trust a client-supplied organization ID without resolving it against the authenticated user's active membership.

### Transaction graph
- CRM Lead → qualified CRM Deal / client relationship.
- EGID Industrial Asset → verification/review → controlled publication.
- EGID Brokerage Case → qualification → assignment → mandate → viewing → offer versions → negotiation → accepted offer → EGID Deal completion.
- EGID Commission snapshot → ERPNext Sales Invoice.
- Payment evidence submitted → Finance review → ERPNext Payment Entry → GL/outstanding reconciliation.
- Each transaction retains an immutable, queryable event/audit timeline.

### Framework reuse
Prefer native Frappe capabilities before custom implementations:
- DocTypes, naming series, Link fields and child tables;
- role permissions, User Permissions, document permission hooks and permission levels;
- Workflow, assignment, comments, communication timeline, notifications and ToDo;
- attachments/private files, reports, print formats, workspace and portal pages;
- scheduler/background jobs and realtime only when operationally justified;
- ERPNext invoices, Payment Entries, GL, projects and tasks.
Custom EGID code must enforce industrial-domain invariants rather than reimplement generic framework services.

## 5. Ordered build phases

### Phase 0 — Runtime and framework contract correctness (P0)

**Goal:** prove EGID is a valid Frappe v16 app and uses only real v16 APIs.

Work:
- Resolve current `frappe.get_roles()` correction and verify all runtime jobs on the current branch head.
- Scan every EGID Python module for unsupported Frappe methods, unsafe SQL, unguarded `ignore_permissions=True`, invalid hooks, missing imports and version-specific assumptions.
- Audit naming/autoname timing, mandatory fields, Link validation, child tables and permission enforcement.
- Confirm install, migrate, after_migrate, uninstall safety and idempotency.
- Pin framework/app versions in the CI matrix; document supported versions explicitly.

Tests:
- clean disposable Bench install on pinned Frappe v16 + MariaDB;
- install ERPNext, CRM and EGID in dependency order;
- migrate twice to prove idempotency;
- run EGID unit/integration tests and smoke verification;
- verify all custom whitelisted methods and controllers load.

Exit gate: all runtime, migration and static checks green on one exact SHA. No warning is silently reclassified as success.

### Phase 1 — Security, identity and tenant isolation (P0)

**Goal:** prevent cross-client, cross-organization and internal-field disclosure.

Work:
- Canonical CRM Organization/Contact mapping and explicit EGID membership.
- Organization resolution on the server for every create/update route.
- Document-level permission checks and list-query filters for every customer-scoped DocType.
- Field-level permission levels for internal assessments, notes, costs and evidence.
- Whitelisted state-changing methods use POST and explicit authorization/CSRF-compatible session behavior.
- Restrict guest/public endpoints to a minimal verified catalogue.
- Separate internal staff, finance, brokerage, operations, auditor, customer and expert roles.
- Audit events are append-only and cannot be modified by customers or ordinary staff.

Tests:
- two organizations and users in each, plus user with no membership;
- positive same-organization access and negative cross-organization list/direct-read/write/delete;
- zero/one/multiple membership create routing;
- role matrix, field-level response checks and Guest denial;
- GET rejection for state-changing APIs; valid and invalid POST/CSRF cases;
- no demo fixture leakage into live catalogue;
- audit tampering denied.

Exit gate: all negative tenant and permission tests pass on real Frappe documents and database.

### Phase 2 — CRM relationship integration (P1)

**Goal:** one source of truth for client identity and engagement.

Work:
- map EGID inquiry intake to CRM Lead where semantics match;
- map qualified opportunity to CRM Deal;
- link Organization and Contact records;
- map EGID case/request IDs to CRM relationship timeline;
- use CRM Tasks, Call Logs, Notes and Communication rather than duplicate activity tables;
- implement ownership, assignment, SLA and official department routing.

Tests:
- lead creation/deduplication and conversion;
- organization/contact relationships;
- case-to-CRM traceability;
- role-based assignment and timeline visibility;
- no duplicate company/contact records.

Exit gate: a client relationship can be followed across CRM and EGID without duplicate identity or broken permissions.

### Phase 3 — Native workflow and transaction center (P1)

**Goal:** one controlled operational lifecycle across EGID.

Work:
- create native Workflow definitions and state/action role rules for asset verification/publication, brokerage mandate, viewing, offer, negotiation, deal completion, commission review and payment verification;
- keep controller validation for domain invariants;
- implement a single transaction reference and timeline across related records;
- add assignment queues, aging/SLA, comments and official internal notifications;
- make actions idempotent and transaction-safe;
- define cancellation, hold, rejection, expiry and reopen policies.

Tests:
- valid/invalid transitions and unauthorized transitions;
- repeated action/idempotency;
- simultaneous offer acceptance and race conditions;
- rollback when any multi-document operation fails;
- complete audit history and correct notification triggers.

Exit gate: end-to-end brokerage lifecycle succeeds and all invalid transitions fail safely.

### Phase 4 — Commission and ERPNext accounting (P1)

**Goal:** make ERPNext the only financial ledger.

Work:
- freeze commission calculation basis from approved mandate/deal snapshots;
- define percentage, fixed and separately agreed commission handling;
- create Sales Invoice through a controlled service and store a Link to it;
- retain bank transfer reference/evidence as a review artifact, not proof of payment;
- after manual Finance approval, create/submit ERPNext Payment Entry allocated to the invoice;
- derive outstanding/partial/paid from ERPNext records;
- define cancellation, reversal, duplicate reference and reconciliation handling.

Tests:
- partial then full payment;
- overpayment and duplicate reference rejection;
- wrong currency, wrong party, wrong invoice and invalid evidence rejection;
- finance-only approval;
- GL and invoice outstanding reconciliation;
- cancellation/reversal;
- concurrent receipts with real DB transactions and independent sessions.

Exit gate: EGID commission, ERPNext invoice, Payment Entry and GL reconcile exactly. No parallel balance source remains.

### Phase 5 — Projects, services, experts and consultation (P2)

**Goal:** extend standard ERPNext/CRM primitives rather than clone them.

Work:
- use ERPNext Project/Task for generic execution plans and dependencies;
- attach EGID industrial milestones: feasibility, licensing, engineering, construction, equipment, commissioning and operation;
- add EGID service catalogue, vetting, expert engagement, consultation booking and responsibility assignment;
- link every service/project to client organization, request, asset or brokerage transaction;
- use CRM task/activity and ERPNext purchasing/stock only where those native domains fit.

Tests:
- project/task dependency and organization scoping;
- service assignment and expert approval;
- consultation lifecycle and manual payment-reference review;
- ownership, permissions, SLA and audit.

Exit gate: a client opportunity can progress into a governed project/service plan without duplicate generic task or customer records.

### Phase 6 — Desk and Portal product experience (P2)

**Goal:** deliver the actual operational product in Frappe.

Work:
- role-based Desk workspaces and admin queues;
- customer/expert Portal pages and navigation;
- Arabic/English translations, RTL/LTR and shared glossary;
- responsive mobile/tablet/desktop layouts;
- dark/light themes where supported by the selected UI approach;
- A4 print formats and bilingual reports;
- loading, empty, error, unavailable and unverified states;
- communication windows and official EGID response routing;
- controlled demo mode, clearly separated from live data.

Tests:
- browser E2E per role at mobile/tablet/desktop;
- RTL/LTR language switching and translated metadata;
- keyboard/accessibility and safe file handling;
- session expiry, deep links, back/forward and refresh;
- no false success, blank critical values or fake live data.

Exit gate: all key user journeys complete through Frappe Desk/Portal with no React dependency.

### Phase 7 — Operational controls and release readiness (P0 release gate)

Work:
- backup/restore rehearsal and migration rollback strategy;
- logging, metrics, queue health, scheduler health and alerting;
- rate limits, file policy, malware scanning integration where available;
- secrets management and least-privilege service identities;
- deployment runbook, incident response, data retention and access review;
- performance tests with realistic synthetic data;
- independent Codex review of exact release candidate and security review;
- optional Grok review only after an authorized integration is available.

Exit gate:
- all phases' tests pass;
- independent review findings are resolved or explicitly accepted with risk owner;
- backup restore and rollback rehearsals pass;
- production environment, secrets, domain and monitoring are approved;
- no unresolved P0/P1 security or financial-integrity findings.

## 6. Required engineering artifacts

Maintain these as living, version-controlled records:
1. Framework capability inventory and adoption matrix.
2. Canonical DocType/field/link map.
3. Role-permission-field matrix.
4. Workflow state/transition/role matrix.
5. API contract inventory (method, HTTP verb, auth, roles, ownership, idempotency).
6. Financial event and ERPNext mapping.
7. Test coverage matrix mapped to acceptance criteria.
8. Migration/version compatibility matrix.
9. Codex/Grok review log with exact SHA and disposition.
10. Release readiness report separating passed, failed, blocked and not tested.

## 7. Definition of done

A module is complete only when all are true:
- its data model and canonical ownership are documented;
- it uses native Frappe/CRM/ERPNext functionality where appropriate;
- its permissions and sensitive fields are tested at the server boundary;
- its workflow is defined and invalid transitions are rejected;
- its integration is idempotent and transaction-safe;
- its tests pass against a disposable real Frappe/MariaDB site;
- its user journey passes in Desk/Portal;
- its audit trail, reports and operational runbook exist;
- independent review findings for that scope are resolved;
- completion evidence points to exact commits, workflow runs and test artifacts.

A green static check, successful package build, code review receipt or one passing smoke test is never enough to call the platform complete.

## 8. Immediate next actions

1. Finish and stabilize the current permission API correction on the exact branch head.
2. Run a full source audit of all 59 EGID Python files, all DocType JSON, hooks, fixtures and tests against the actual Frappe v16 API.
3. Fix framework incompatibilities before adding more features.
4. Complete tenant/security tests before any real client records are loaded.
5. Map current brokerage DocTypes to native Workflow and ERPNext financial objects.
6. Add real MariaDB integration tests for the entire brokerage lifecycle.
7. Only after the Frappe foundation and user journeys are stable, prepare a dedicated review PR or safe review mechanism for Codex against the exact release candidate SHA. Do not use stale PR #57 as a proxy.
8. Keep Grok as an optional independent reviewer, not a dependency or an assumed connected tool.

**Final principle:** learn the framework's real contracts first, reuse native capabilities second, add EGID domain logic third, then prove the full lifecycle with real database tests and independent review. No parallel framework, duplicate ledger or unverified production claim.
