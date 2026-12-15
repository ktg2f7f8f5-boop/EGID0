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


---

## 9. Post-upgrade workstream — OpenAI GPT and Meta Muse Code agents

**Status:** Approved roadmap addition; implementation and external activation are deferred until Phases 0–7 pass their Frappe v16 release gates. This section does not authorize production deployment, secret provisioning, paid usage, repository merges, or changes to EGID1.

### 9.1 Verified starting point

The repository already contains an advisory Agent Runtime with:
- a durable task ledger, idempotent task creation, SQLite leases, bounded retries, worker heartbeats, stale-worker fencing, a provider circuit breaker and manager-owned human-review queue;
- a registry for 17 internal agent roles, currently seeded in Draft;
- one shared four-provider advisory review engine (Gemini, Claude, Grok and DeepSeek), rather than 17 independent specialist execution runtimes;
- a colocated worker and process supervisor, with `EGID_WORKER_ENABLED=false` by default;
- a Frappe Desk operations page and signed Frappe-to-runtime human identity bridge, both requiring private deployment and secret configuration.

The current OpenAI/GPT Frappe assistant is an informational assistant, not a repository coding agent or autonomous task executor. The repository documentation describes Codex as a separate downstream implementation path after approved scope. No Meta Muse Code adapter or configured Meta execution connection is established by the inspected runtime configuration. The successful Agent Runtime CI run proves its tested container/API/worker smoke path, not external hosting, Frappe integration, or production readiness.

### 9.2 Target agent roles

**A. EGID OpenAI / GPT agent**
- Primary role: requirements decomposition, architecture and framework analysis, task planning, code/test review, evidence synthesis and independent review of implementation diffs.
- Optional execution role: only through a separately approved OpenAI/Codex execution adapter, in an isolated worktree and with a task-specific tool manifest.
- Integration: use the OpenAI API server-side through a dedicated provider adapter; do not treat the user's ChatGPT subscription or this interactive chat session as a persistent background worker.
- Existing Frappe assistant remains a separate informational customer/staff guidance surface. It must not inherit repository write tools or privileged business actions.

**B. Meta Muse Code agent**
- Primary role: bounded implementation, debugging, command/test execution and CI work inside an isolated checkout/worktree.
- Integration: run the Meta Muse Code CLI/SDK as a dedicated worker adapter on a private execution host or controlled CI runner. Use the installed version's supported headless/workflow capabilities; verify workflow-engine availability before depending on multi-agent workflows.
- Keep Meta authentication and billing credentials in the host secret manager. Do not expose them to Frappe browser sessions, source control or task payloads.

**C. Existing independent review crew**
- Retain Gemini, Claude, Grok and DeepSeek as separate advisory reviewers where their provider access and data-processing terms are approved.
- Preserve dissent and provider failures; never use majority voting as a release approval.
- The implementation agent must not be the sole reviewer of its own changes.

**D. Human authority**
- A named EGID human manager owns each agent and task.
- The platform owner or delegated release authority approves consequential actions.
- Agents cannot approve their own output, grant permissions, publish opportunities, contact clients, alter financial records, merge pull requests or deploy.

### 9.3 Orchestration and hand-off contract

Use the existing EGID task ledger and Frappe AI Operations workspace as the control plane, extended with versioned provider adapters:

1. Human-approved task contract: objective, repository, exact branch/base SHA, allowed paths, prohibited paths, acceptance tests, deadline, cost/token ceiling and data classification.
2. GPT planning: produce a bounded implementation plan, risks and test matrix; it does not silently expand scope.
3. Meta implementation: work only in a disposable isolated worktree/branch; capture command logs, changed paths, diff and test evidence.
4. Independent review: GPT and the approved review crew inspect the exact resulting SHA and diff; preserve disagreements and unresolved findings.
5. CI validation: run focused tests, complete relevant suites, security checks and Frappe v16 runtime tests.
6. Human decision: confirm, return for correction, escalate or reject. A confirmed review is not an automatic merge or deployment instruction.
7. Evidence retention: store task IDs, agent/version/model, prompt/config digest, source SHA, output digest, changed paths, test run IDs, review decisions, cost/usage metadata and timestamps. Do not retain secrets or prohibited customer data.

Each provider adapter must declare a stable agent ID/version, input/output schema, allowed tools, data scopes, timeout, concurrency, retry, budget, evaluation suite, owner and rollback target.

### 9.4 Security and isolation requirements

- Start both new adapters in read-only mode.
- Permit writes only to disposable worktrees and the specifically approved feature branch; never grant direct access to `main`, EGID1, production databases, production Frappe sites, customer records or deployment credentials.
- Enforce path allowlists, deny-by-default network egress, OS/container sandboxing, least-privilege GitHub tokens and per-task resource limits.
- Separate model/API secrets from repository tokens and Frappe service credentials.
- Require explicit human approval for dependency changes, credential/configuration changes, commits outside the approved feature branch, PR creation where it can trigger deployment, merge, release and deployment.
- Keep provider data submission limited to approved source code and synthetic/redacted test context. Review provider retention and training terms before non-public code is sent.
- Preserve the existing signed Frappe human-principal assertion, replay protection, manager ownership and append-only application audit controls; production audit shipping and restore drills remain mandatory.
- A provider outage or agent failure must queue/escalate work, not silently switch to an unapproved model or broader permission set.

### 9.5 Delivery sequence after Frappe upgrade

**A8.1 — Upgrade exit confirmation:** Phases 0–7 pass on one exact release-candidate SHA, including Frappe v16 + MariaDB runtime, CRM/ERPNext integration, tenant isolation, RBAC/SoD, Desk/Portal E2E, backup/restore and independent security review.

**A8.2 — Adapter contracts:** define provider-neutral task, result, event, tool-scope and approval schemas; add OpenAI and Meta adapters behind feature flags. Keep the existing four-provider review engine unchanged until compatibility tests pass.

**A8.3 — Isolated runner:** provision an approved private runner with persistent task/audit storage, separate ephemeral workspaces, OS sandboxing, resource limits, monitoring and verified backup/restore. Hosting and API costs require owner approval before provisioning.

**A8.4 — GPT pilot:** test planning, read-only repository review, test-log analysis and review of a synthetic change. Verify server-side key handling, usage limits, redaction and failure handling.

**A8.5 — Meta pilot:** run Muse Code against a synthetic repository task in an isolated worktree. Verify approval prompts, sandbox enforcement, command capture, cancellation, retry, output capture and no access outside the allowlist. Test parallel workflows only if supported by the installed release.

**A8.6 — Cross-agent hand-off:** GPT creates a bounded task; Meta implements; GPT plus the independent review crew review the exact diff; CI validates; a human manager records the final disposition. Test disagreement, partial provider failure, duplicate delivery, worker crash, stale lease, timeout, budget exhaustion and rollback.

**A8.7 — Controlled activation:** activate one narrowly scoped task class at a time after evidence-based human approval. Expand only after canary quality, security, latency, cost and recovery targets are met.

### 9.6 Acceptance criteria

- OpenAI and Meta adapters are independently versioned and can be paused/replaced without stopping Frappe or unrelated EGID services.
- Both adapters pass least-privilege, sandbox escape, path-boundary, secret-redaction and network-egress tests.
- No agent can access EGID1, production secrets, customer personal data or production business-write endpoints.
- Every task is attributable to a human requester, assigned agent/version and human manager.
- Retries and worker replacement do not duplicate task records or permit stale-worker completion.
- Provider disagreement, partial failure and unavailable services remain visible in the review record.
- A successful agent run never equals human approval, PR merge or deployment.
- Frappe runtime, security, backup/restore and browser acceptance gates remain green on the exact SHA used for the pilot.
- Measured cost, latency, failure rate and task quality are visible before any expansion.

**Activation boundary:** this is a committed post-upgrade workstream in the roadmap, not an instruction to activate agents now. The current worker remains disabled until its existing deployment gates and the new GPT/Meta-specific gates are independently satisfied.
