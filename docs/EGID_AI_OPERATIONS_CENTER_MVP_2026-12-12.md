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

Activation requires a human approval/certification evidence reference. The API currently identifies the configured admin actor using server configuration; production SSO/user identity integration is still required.

## Security constraints

- Registry and lifecycle APIs require the separate admin bearer credential.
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

- Worker process supervisor, task queue, retries, circuit breaker, health monitoring.
- Human review inbox for domain-agent outputs beyond the existing advisory review decision flow.
- Frappe DocTypes/UI for the operations dashboard.
- Model/provider switching UI.
- Automatic agent creation, self-modification, self-approval, or automatic retirement.
- Production deployment or live customer data.

These follow as separate increments after this control-plane MVP is tested and accepted.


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

Detailed mandates, source policy, public-contact boundaries, data records, cadence, KPIs and release gates are defined in [EGID_MARKET_INTELLIGENCE_AND_RELATIONSHIP_AGENTS_2026-12-12.md](EGID_MARKET_INTELLIGENCE_AND_RELATIONSHIP_AGENTS_2026-12-12.md). These role definitions do not assert that the runtime registry has been seeded with these agents yet. All external distribution, prospect outreach and greetings remain human-approved; personal occasions require voluntarily supplied/confirmed data and consent. No private financial data collection or inferred personal contact details are permitted.



## Scope extension — Reverse Engineering & Applied Research Office

Add a separately governed internal research function, led by a human-appointed Head of Reverse Engineering & Applied Research and coordinated by the EGID AI Manager. Initial specialist roles: Systems & Product Reverse Engineering Analyst; Industrial Process & Production Systems Analyst; Software Architecture & Workflow Analyst; Business Model & Competitor Teardown Analyst; Research Synthesis & Evidence Analyst; Solution Design & Options Analyst; Validation, Risk & Quality Reviewer. The detailed mandate, research method, report format, safeguards, integration points, KPIs and initial work queue are specified in [EGID_REVERSE_ENGINEERING_RESEARCH_OFFICE_2026-12-12.md](EGID_REVERSE_ENGINEERING_RESEARCH_OFFICE_2026-12-12.md).

These roles are proposed registry entries only; do not represent them as seeded or active until implemented and verified. They operate read-only at first, use only authorized materials and tests, preserve evidence provenance, and provide options/recommendations for human review. No unauthorized access, circumvention, proprietary copying, intrusive testing, autonomous production changes or decision authority is permitted.

## Replaceability and oversight standard

The registry now seeds six additional logical roles in Draft: Research, Reverse Engineering and Growth Intelligence; Reverse Engineering and Applied Research; Market and Competitor Intelligence; SEO Intelligence; Marketing and Growth; and AI Governance and Oversight Supervisor. This is metadata registration only, not worker deployment or activation.

The required successor-version, task continuity, independent policy plane, audit retention, supervisor-outage behavior, staged cutover and rollback design is defined in [EGID_AGENT_RESILIENCE_REPLACEMENT_AND_OVERSIGHT_2026-12-12.md](EGID_AGENT_RESILIENCE_REPLACEMENT_AND_OVERSIGHT_2026-12-12.md). Worker failover, durable queues, immutable version manifests, circuit breakers and rollback are still implementation gaps and must pass failure-injection tests before production use.

## Data intelligence and fixed reporting extension

The reporting design covers AI agents, employees, customers, supervisors, departments, market/SEO/marketing and platform controls, with minute, hourly, daily, weekly, monthly, quarterly, semiannual and annual cadences. See [EGID Data Intelligence, Monitoring and Fixed Reporting System](EGID_DATA_INTELLIGENCE_MONITORING_AND_FIXED_REPORTING_2026-12-12.md) and the machine-readable schedule at `agent-runtime/policies/reporting-cadence.yaml`. This is a design/configuration artifact only: no durable scheduler, unified event store, source adapters or live periodic report generation is deployed yet. Do not describe reports as live until ingestion, reconciliation, access controls and scheduled execution pass acceptance tests.
