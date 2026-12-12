# EGID AI Operations Center — MVP Technical Specification
**Version:** 1.0 · **Date:** 12 December 2026 · **Branch:** `EGID-UNIFIED-FRAPPE-CORE`

## Objective

Deliver a safe control plane for internal EGID agents: human-administered registry, lifecycle state machine, direct/backup supervision, manager review, and an optional bounded advisory worker. Lifecycle metadata does not itself activate a worker; execution requires an explicit task assignment, an Active agent, a direct human manager, configured provider credentials and EGID_WORKER_ENABLED=true.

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
- Registry status alone is never interpreted as runtime readiness. Worker enablement, process heartbeat, provider readiness and lease health are separate signals exposed by the authenticated worker status endpoint.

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
11. Atomic task claim prevents two workers from owning the same lease.
12. Expired leases are fenced and reclaimed with bounded retries.
13. Provider circuit breaker opens and permits only a half-open recovery probe.
14. Successful execution always creates pending human review; the worker cannot approve itself.
15. Sensitive task context is blocked and redacted before model-provider submission.

## Explicitly not in MVP

- Production deployment, private Frappe/runtime connectivity, provider credentials and real manager identities.
- Model/provider switching UI and live provider routing controls.
- Automatic cross-agent substitution, staged agent-version cutover and rollback.
- Automatic agent creation, self-modification, self-approval, or automatic retirement.
- External tamper-resistant audit shipping and production restore drills.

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

The registry now seeds six additional logical roles in Draft: Research, Reverse Engineering and Growth Intelligence; Reverse Engineering and Applied Research; Market and Competitor Intelligence; SEO Intelligence; Marketing and Growth; and AI Governance and Oversight Supervisor. These roles remain in Draft. Role-specific advisory execution profiles exist, but they do not constitute separate model instances or authorize activation.

The required successor-version, task continuity, independent policy plane, audit retention, supervisor-outage behavior, staged cutover and rollback design is defined in [EGID_AGENT_RESILIENCE_REPLACEMENT_AND_OVERSIGHT_2026-12-12.md](EGID_AGENT_RESILIENCE_REPLACEMENT_AND_OVERSIGHT_2026-12-12.md). Durable task leases, bounded retries, a provider circuit breaker and a colocated process supervisor are now implemented with isolated tests. Automatic cross-agent substitution, immutable agent-version manifests, staged cutover/rollback and broader failure-injection tests remain gaps before production use.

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

**Deployment boundary:** the page, bridge, worker and runtime endpoints are committed to the repository. The worker is disabled by default. No Frappe site, private runtime host, secret exchange, real provider credentials, production audit shipping or production worker process has been provisioned in this branch. GitHub Pages remains a static preview only.

## Implemented extension — Durable advisory task execution

The runtime now includes a separate worker loop and process supervisor:
- Atomic task claims backed by SQLite leases and unique lease tokens.
- Lease heartbeats, expiry detection and stale-worker fencing.
- Bounded retries with exponential backoff and a dead-letter state.
- Provider-pool circuit breaker with closed/open/half-open recovery.
- Worker process restart with bounded backoff, colocated with the API so both use the same persistent SQLite volume.
- Versioned advisory profiles for all 17 registered roles. Profiles define role mission, expected deliverables and hard boundaries; they do not grant tools or create independent specialist model instances.
- The execution adapter uses the existing four-provider advisory review engine. It preserves partial-provider outcomes and records result JSON plus SHA-256 digest.
- Sensitive contact, identity, banking and secret-like patterns are detected locally; flagged task text is redacted and sent to manager review without provider submission.
- Every successful execution moves to the assigned human manager's review queue. Failure exhaustion and quarantine also create human review items.
- Task assignment/substitution is enforced server-side: only the task's current direct manager, backup manager, or configured owner can reassign. Operations administrators may escalate but cannot reassign another manager's task.
- The Frappe manager UI exposes eligible Active substitutes and requires a recorded reason; only capability-matched agents with direct managers are offered.
- GET /v1/ops/workers and the Frappe Desk health panel report worker switch, heartbeat, leases, retries, dead-letter counts and circuit state.

The worker is disabled by default and requires explicit private-host configuration. It processes only explicitly assigned tasks for Active agents with direct human managers. It cannot communicate with customers, publish, spend, write production data or approve results. The same runtime service and persistent /data volume must host API and worker while SQLite is used; do not split them into services with separate volumes.

**Not yet production-ready:** no external hosting, volume, provider keys, real human principals, deployed Frappe bridge, production audit export or disaster-recovery drill has been configured by these code changes. The regex data guard is defense-in-depth, not a substitute for human data minimization and approved provider data-processing terms.