# EGID Data Intelligence, Monitoring and Fixed Reporting System

**Date:** 12 December 2026  
**Status:** Approved design baseline; scheduler and source integrations are not yet live  
**Timezone:** Africa/Cairo  
**Scope:** EGID0 only; no changes to EGID1 or main.

## 1. Objective

Create a unified reporting and analytics function that monitors operational data and produces consistent, period-based reports covering AI agents, employees, customers, supervisors, departments, services and platform operations. Reports must support decisions and corrective actions, not merely display activity counts.

## 2. Reporting cadence

The canonical machine-readable schedule is `agent-runtime/policies/reporting-cadence.yaml`. It defines:
- Every minute: operational pulse, heartbeats, queue depth, failed jobs, security events and data freshness. This is an alert/telemetry snapshot, not an employee productivity score or formal management report.
- Hourly: agent/task outcomes, review backlog, exceptions, source freshness and usage/cost.
- Daily: operations, customer-service workflow, assets, brokerage, projects, services, quality, security and data completeness.
- Weekly: trends, SLAs, backlog aging, SEO/marketing, market intelligence and corrective actions.
- Monthly: management KPI pack, customer experience, workflow quality, agent quality/cost, growth and risk.
- Quarterly (3 months): governance, access review, agent lifecycle, incidents, restore drills, market position and controls.
- Semiannual (6 months): strategy, portfolio, workforce capabilities, agent portfolio, architecture and retention.
- Annual: full-year performance, strategy delivery, market/customer trends, workforce development, resilience and next-year plan.

All schedules use Africa/Cairo local time. Scheduler must account for daylight-saving/time-zone database changes and use idempotent period keys to avoid duplicate reports. A late or missed run must be recorded and safely backfilled; it must not create duplicate period reports.

## 3. Reporting domains and audiences

### AI agents
Per agent and immutable version: task volume, eligible/completed/failed/timeout counts, human acceptance and material correction rates, evidence coverage, policy violations, latency, cost, queue age, retries, availability, lifecycle transitions, provider failure and replacement/rollback events. Report by task class and version; never compare agents without normalizing task difficulty and sample size.

### Employees and supervisors
Use role-appropriate workflow measures: assigned workload, completed deliverables, overdue work, SLA adherence, rework, quality-review outcomes, escalation handling, training/capability progress and approved objectives. Provide an employee with access to their own records and correction/dispute path. Managers see only their reporting line and legitimate operational scope; HR-restricted information stays in HR permissions. Do not infer performance from keystrokes, screen monitoring, online presence, message count or other intrusive proxies. Small-team reports must suppress or aggregate sensitive comparisons where individuals could be identified.

### Customers
Track service journey and aggregate customer outcomes: inquiry/response SLA, onboarding completeness, request progress, milestone delivery, complaint acknowledgment/resolution, satisfaction where explicitly collected, repeat requests and channel outcomes. Customer-level details are restricted to assigned authorized staff. Management reports should default to aggregate/de-identified summaries. No use of private customer data for unrelated marketing.

### Supervisors and departments
Track queue health, review aging, approvals, exceptions, SLA breaches, workload balance, unresolved risks, corrective-action ownership and closure evidence. Supervisors are measured on process quality and timely resolution, not on maximizing approvals or suppressing escalations.

### Market, SEO and marketing
Track search impressions/clicks/CTR/position where verified provider data is connected; indexed pages, technical errors, qualified organic inquiries, content freshness and approved source coverage. Campaign reporting includes budget only when authorized financial sources are integrated, spend, reach, qualified outcomes, conversion and attribution confidence. Market signals must retain source, observation timestamp, geography, confidence and freshness.

### Platform, security and data quality
Track service availability, pipeline lag, stale sources, access events, backup/restore evidence, policy violations, data completeness, duplicate records, failed integrations and report-generation status.

## 4. Standard report contract

Every report must contain:
1. Report ID, report family, period, cadence, version and generated timestamp.
2. Intended audience, access classification and named owner.
3. Executive summary and explicit exceptions.
4. KPI table with definition, numerator, denominator, target, actual, trend, sample size and status.
5. Data completeness, freshness, source watermarks and unavailable sources.
6. Breakdown by department/role/agent/version/service/channel only where permitted.
7. Root-cause analysis distinguishing fact, inference and hypothesis.
8. Risks, corrective actions, owner, due date and closure evidence.
9. Prior-period comparison and methodology/version changes.
10. Human reviewer and approval status before management distribution.

Status values: `verified`, `provisional`, `incomplete`, `stale`, `not_available`. Missing values must never be rendered as zero. Estimates must be explicitly labeled and include assumptions.

## 5. Fixed report library

- Minute Operational Pulse
- Hourly Exceptions and Agent Operations
- Daily EGID Operations Report
- Weekly Department and Performance Review
- Monthly Management KPI Pack
- Quarterly Governance and Risk Review
- Semiannual Strategy and Capability Review
- Annual EGID Performance and Strategy Report

Each report family has a versioned template, fixed metric definitions and period boundaries. New metrics require a data dictionary entry and owner. Definitions cannot be changed retroactively without a new methodology version and restatement note.

## 6. Data pipeline and architecture

Required flow:
1. Permissioned source adapters collect events and snapshots from Frappe DocTypes, agent runtime audit/task store, approved CRM/customer workflows, HR-authorized records, platform monitoring and connected SEO/marketing providers.
2. Normalize events into a canonical event envelope: event_id, event_type, occurred_at_utc, ingested_at_utc, actor_type, actor_ref, subject_ref, source_system, source_record_ref, correlation_id, classification, schema_version and payload_digest.
3. Validate schema, ownership, timestamps, duplicates, completeness and source freshness.
4. Store immutable raw event evidence separately from curated reporting facts.
5. Aggregate using versioned metric definitions and period keys.
6. Generate report snapshot and digest; write to controlled report store.
7. Apply role-based access, review and approval before distribution.
8. Monitor the pipeline itself: ingestion lag, failed jobs, missing sources, report lateness and reconciliation differences.

The minute pulse should query lightweight health/queue telemetry, not scan every customer or employee record each minute. Heavy aggregations run on their appropriate cadence.

## 7. Report integrity and corrections

- Every generated report is an immutable snapshot with a content digest and source watermark manifest.
- Re-running the same period with the same source watermark and methodology is idempotent.
- Corrected source data produces a new revision linked to the superseded report, with correction reason and reviewer.
- No report may be silently overwritten or deleted by an agent.
- Agent-generated commentary is labeled as AI analysis; source facts and calculated metrics remain separately inspectable.
- Reports affecting employee or customer decisions require human review and an appeal/correction route.

## 8. Privacy, access and safeguards

- Enforce least privilege by role, department, assigned customer, report classification and purpose.
- Keep personal, HR, financial and sensitive customer fields out of broad reports unless specifically authorized.
- Apply aggregation thresholds and suppression to prevent re-identification in small cohorts.
- Define retention and deletion schedules with legal review; retain audit metadata only as required.
- Log report views, exports, approvals and access denials.
- No automated disciplinary, hiring, customer eligibility, pricing, credit, or commercial decision based solely on report scores or AI interpretation.
- External distribution, customer communications and campaign launches require explicit human approval.

## 9. Owners and operating responsibility

- Data & Analytics owner: metric dictionary, data quality and reporting pipeline.
- Department owners: source correctness and action plans.
- AI Governance: agent performance, safety, provenance and model/provider costs.
- HR owner: employee-data access and fair-use review.
- Customer Operations: customer journey definitions and complaint controls.
- Security/Platform Ops: availability, access, backups and incident telemetry.
- Management: approves targets, recipients and material methodology changes.

## 10. Activation gates and current status

This document and cadence YAML define the approved reporting design only. The existing KPI framework is a metric catalogue; it is not proof that its sources are instrumented. At this commit:
- no minute/hour/day/... report scheduler has been deployed;
- no unified event warehouse or report snapshot store is live;
- HR, CRM, SEO, marketing and customer source connectors have not been confirmed as integrated;
- no report should be represented as generated from live EGID operational data until source ingestion and reconciliation are demonstrated.

Before activation: implement source adapters and data dictionary; add durable scheduler with idempotency, retries and missed-run recovery; implement report storage/versioning; configure role access and review workflow; run shadow reports for at least two full cycles; reconcile totals with source systems; then obtain human approval to publish each report family.
