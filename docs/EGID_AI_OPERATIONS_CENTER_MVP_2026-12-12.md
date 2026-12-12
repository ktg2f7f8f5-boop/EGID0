# EGID AI Operations Center — MVP Technical Specification
**Version:** 1.0 · **Date:** 12 December 2026 · **Branch:** `EGID-UNIFIED-FRAPPE-CORE`

## Objective

Deliver the smallest safe control plane for internal EGID agents: a human-administered registry, lifecycle state machine, and review/audit trail. This MVP manages agent metadata and lifecycle state only; it does not start workers or grant execution permissions.

## Existing baseline discovered

- `agent-runtime` is a private server-side advisory CrewAI service for independent model reviews.
- It already has separate API/admin bearer credentials and SQLite audit metadata.
- `agent-permissions.yaml` defaults to advisory-only, no database/storage/external-write/deployment access.
- Frappe has a separate authenticated assistant endpoint. Its current audience/role policy must be reviewed before any internal specialist-agent handoff is connected.
- Existing four-model review decisions record a human decision but explicitly do not execute the decision.

## MVP components

### A. Agent Registry

Canonical record fields:
- `agent_id` (stable immutable key)
- `display_name`, `purpose`
- `status`, `version`
- `internal_only=true`
- `customer_contact=false`
- `decision_authority=false`
- creation/update timestamps and last lifecycle event

Initial logical entries are seeded as Draft: AI Manager, Industrial Asset Analyst, Brokerage Analyst, Investor Requirements Analyst, Expert Directory Analyst, Project Workflow Analyst, Services Quality Analyst, Knowledge & Research Analyst, Quality & Compliance Auditor, SEO & Search Quality Analyst, and Continuous Improvement Analyst.

### B. Lifecycle Manager

Admin-only endpoints:
- `GET /v1/ops/agents` — list registry records.
- `POST /v1/ops/agents/{agent_id}/lifecycle` — request a human lifecycle transition with reason and evidence reference.
- `GET /v1/ops/agents/{agent_id}/history` — view lifecycle history.

The lifecycle endpoint records state only. It does not provision, launch, pause, or delete a worker. Activation requires an evidence reference. All transitions are validated against the state machine. Retired records cannot be reactivated; create a successor version instead.

### C. Lifecycle Audit

Append-only through the application API:
- event ID, agent ID
- previous and next status
- configured human actor identity
- reason and evidence reference
- UTC timestamp

The runtime SQLite volume must be private, persistent, access-controlled, and backed up. Database-level tamper resistance and external log shipping remain a production-hardening item.

## State transition policy

| From | Allowed targets |
|---|---|
| Draft | Testing, Retired |
| Testing | Draft, Approved, Paused, Retired |
| Approved | Active, Testing, Paused, Retired |
| Active | Paused, Maintenance, Retired |
| Paused | Testing, Approved, Maintenance, Retired |
| Maintenance | Testing, Paused, Retired |
| Retired | none |

Activation requires both a human approval/certification evidence reference and an assigned direct human manager. If no manager is assigned, the escalation authority is the EGID owner and senior management, but this fallback does not replace direct supervision. Privileged writes now require a short-lived HMAC-signed Frappe human principal; the runtime consumes a one-time nonce and rejects replay. The Frappe session identity is the audit actor.

## Security constraints

- Registry reads require the private admin bearer credential; privileged writes require the admin bearer credential plus the trusted Frappe HMAC identity assertion.
- No browser-side secret or provider credential.
- No agent can call lifecycle APIs using its normal agent token.
- No API for self-granting tools, changing role permissions, or deleting audit records.
- No direct customer communication, publishing, financial action, official reply, or decision authority.
- Existing tool allowlists remain deny-by-default.
- No registry status is interpreted as runtime readiness until a worker supervisor and health checks are implemented.

## Acceptance tests required

1. Registry seeds all logical agents in Draft and is idempotent.
2. Missing/invalid admin authentication is rejected.
3. Unknown agent returns 404.
4. Invalid state transition returns conflict and leaves state unchanged.
5. Active transition without evidence reference is rejected.
6. Valid transition writes exactly one audit event.
7. Lifecycle history is readable only by admin.
8. Retired agent cannot be reactivated.
9. No lifecycle endpoint launches a worker or executes business actions.
10. Registry/audit persistence survives service restart when mounted volume is configured.

## Explicitly not in MVP

- Production worker process supervisor, durable execution queue, leases, retries, circuit breaker and health monitoring.
- Model/provider switching UI and live provider routing controls.
- Automatic agent creation, self-modification, self-approval, or automatic retirement.
- Production deployment, live customer data, and external audit-log shipping.

The manager-owned review queue and Frappe Desk operations page are implemented as an API-backed MVP, but still require a deployed Frappe site, private runtime, and configured secrets before operational use.

## Scope extension — Market Intelligence & Relationship portfolio

The registry roadmap must include the following separately manageable specialist roles, initially Draft and advisory-only:
- Market & Competitor Intelligence
- Metals & Industrial Inputs Monitor
- Sector & Industrial Activity Analyst
- FX, Capital Flows & Markets Analyst
- Entrepreneur & Investor Discovery Analyst
- Relationship & Outreach Preparation Agent
- Client Milestones & Greetings Coordinator
- Market Intelligence Editor / Quality Reviewer

Detailed mandates, source policy, public-contact boundaries, data records, cadence, KPIs and release gates are defined in [EGID_MARKET_INTELLIGENCE_AND_RELATIONSHIP_AGENTS_2026-12-12.md](EGID_MARKET_INTELLIGENCE_AND_RELATIONSHIP_AGENTS_2026-12-12.md). The registry currently includes the overlapping Market and Competitor Intelligence, SEO Intelligence, and Marketing and Growth roles as Draft. The remaining specialist roles in this portfolio are design definitions and are not yet separate registry entries. All external distribution, prospect outreach and greetings remain human-approved; personal occasions require voluntarily supplied/confirmed data and consent. No private financial data collection or inferred personal contact details are permitted.



## Scope extension — Reverse Engineering & Applied Research Office

Add a separately governed internal research function, led by a human-appointed Head of Reverse Engineering & Applied Research and coordinated by the EGID AI Manager. Initial specialist roles: Systems & Product Reverse Engineering Analyst; Industrial Process & Production Systems Analyst; Software Architecture & Workflow Analyst; Business Model & Competitor Teardown Analyst; Research Synthesis & Evidence Analyst; Solution Design & Options Analyst; Validation, Risk & Quality Reviewer. The detailed mandate, research method, report format, safeguards, integration points, KPIs and initial work queue are specified in [EGID_REVERSE_ENGINEERING_RESEARCH_OFFICE_2026-12-12.md](EGID_REVERSE_ENGINEERING_RESEARCH_OFFICE_2026-12-12.md).

The Reverse Engineering and Applied Research Analyst is seeded as a Draft registry entry. The other specialist functions remain proposed roles and are not separate registry entries yet. They operate read-only at first, use only authorized materials and tests, preserve evidence provenance, and provide options/recommendations for human review. No unauthorized access, circumvention, proprietary copying, intrusive testing, autonomous production changes or decision authority is permitted.

## Replaceability and oversight standard

The registry now seeds six additional logical roles in Draft: Research, Reverse Engineering and Growth Intelligence; Reverse Engineering and Applied Research; Market and Competitor Intelligence; SEO Intelligence; Marketing and Growth; and AI Governance and Oversight Supervisor. This is metadata registration only, not worker deployment or activation.

The required successor-version, task continuity, independent policy plane, audit retention, supervisor-outage behavior, staged cutover and rollback design is defined in [EGID_AGENT_RESILIENCE_REPLACEMENT_AND_OVERSIGHT_2026-12-12.md](EGID_AGENT_RESILIENCE_REPLACEMENT_AND_OVERSIGHT_2026-12-12.md). Worker failover, durable queues, immutable version manifests, circuit breakers and rollback are still implementation gaps and must pass failure-injection tests before production use.

## Data intelligence and fixed reporting extension

The reporting design covers AI agents, employees, customers, supervisors, departments, market/SEO/marketing and platform controls, with minute, hourly, daily, weekly, monthly, quarterly, semiannual and annual cadences. See [EGID Data Intelligence, Monitoring and Fixed Reporting System](EGID_DATA_INTELLIGENCE_MONITORING_AND_FIXED_REPORTING_2026-12-12.md) and the machine-readable schedule at `agent-runtime/policies/reporting-cadence.yaml`. This is a design/configuration artifact only: no durable scheduler, unified event store, source adapters or live periodic report generation is deployed yet. Do not describe reports as live until ingestion, reconciliation, access controls and scheduled execution pass acceptance tests.


## Implemented extension — Human supervision and manager-owned review

The current branch now implements:
- Per-agent direct manager, backup manager, review scope, assignment reason, effective timestamp and default escalation to EGID owner/senior management.
- Manager assignment history with application-level append-only protections.
- Activation gate: no agent can become Active without a direct human manager and approval evidence.
- Task assignment snapshots the manager and backup manager. Agent completion, failure or explicit human-review status creates a pending manager review; the agent cannot confirm its own output.
- Human decisions: the assigned manager or backup manager can confirm, return for correction, or escalate; configured owner principals may make any decision; configured operations administrators may escalate only.
- Changing an agent manager transfers its open task reviews to the new manager and records the transfer in the task audit.
- Direct/backup managers see only their assigned agents and review items. Full-registry visibility is limited to explicitly configured owner and operations-admin principals.
- Model review decisions also record the human principal.

The Frappe Desk page is named **EGID AI Operations**. It provides manager assignment, supervision visibility, the manager review queue, and confirm/return/escalate actions. Frappe roles are System Manager, EGID AI Operations Manager, and EGID AI Agent Supervisor. The supervisor role is scoped to assigned records; only System Manager and EGID AI Operations Manager can change manager assignments.

The runtime bridge is server-to-server. The browser never receives the runtime admin token or HMAC secret. The Frappe site must privately configure egid_agent_runtime_url, egid_agent_admin_token and egid_agent_proxy_secret; the runtime must privately configure the matching EGID_AGENT_ADMIN_TOKEN and EGID_TRUSTED_PROXY_SECRET. Explicit owner and operations-admin principal allowlists must be provisioned with real Frappe user IDs. No real human manager identities have been invented or preassigned.

**Deployment boundary:** the page, bridge and runtime endpoints are committed to the repository and covered by static/runtime CI as those runs complete. They are not yet a live operational system: no Frappe site, private runtime host, secret exchange, SSO deployment, production audit shipping or worker processes have been provisioned in this branch. GitHub Pages remains a static preview only.
