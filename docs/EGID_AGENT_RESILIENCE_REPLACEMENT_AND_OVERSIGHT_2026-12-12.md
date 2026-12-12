# EGID Agent Resilience, Replacement and Oversight Standard

**Date:** 12 December 2026  
**Status:** Architecture baseline — implementation gates remain open  
**Scope:** EGID0 only. EGID1 and `main` are out of scope.

## 1. Binding design rule

Every specialist agent is a replaceable, versioned component. No agent owns the platform, the task queue, policy enforcement, or another agent's identity. Agent failure, retirement, upgrade, or provider outage must not cause unrelated EGID services or healthy agents to stop.

This standard applies equally to the AI Governance and Oversight Supervisor. It is not a single point of failure and is not the enforcement authority for security policy.

## 2. Separation of control planes

1. **Agent registry:** stable logical `agent_id`, immutable version records, purpose, lifecycle state, owner, compatibility contract and evidence references.
2. **Task plane:** durable task records, idempotency keys, leases, retry policy, deadlines, queue state and routing policy. Tasks must not be stored only in an agent's memory.
3. **Policy plane:** server-side deny-by-default permissions, independent of model output and supervisor availability.
4. **Execution plane:** isolated workers/adapters with bounded time, concurrency, cost and tool scopes.
5. **Audit plane:** append-only lifecycle, routing, tool, review and approval events, stored separately from disposable worker state.
6. **Human review plane:** named human owner/reviewer/approver; no agent approves its own consequential output.

## 3. Lifecycle and replacement protocol

Lifecycle remains: Draft → Testing → Approved → Active → Paused/Maintenance → Retired. Retired versions are immutable and cannot be reactivated. A replacement receives a new version or successor identity.

A safe replacement uses a staged cutover:
- register successor version without changing the active route;
- run contract, permission, quality, security and load tests in isolation;
- compare outputs against a fixed evaluation set and preserve disagreements;
- approve the exact version, configuration digest and tool-scope manifest;
- route a small canary share of eligible tasks;
- verify outcome, latency, cost, error and policy metrics;
- gradually shift traffic, then drain old in-flight work;
- retain rollback route to the prior non-retired version until cutover acceptance;
- retire the predecessor only after reconciliation and human approval.

A version change invalidates prior approval if its model, prompt, tools, permissions, configuration or evaluation baseline changes.

## 4. Failure containment and continuity

- Worker crash: lease expires; task is retried with bounded backoff or returned to a durable review queue.
- Provider outage: use only a pre-approved compatible provider adapter; otherwise queue the task. Never silently switch to an unapproved provider.
- Agent unavailable: route only to a pre-approved substitute that declares the same task contract and sufficient permissions; otherwise hold for human assignment.
- Repeated failure or policy violation: circuit-break the affected agent/version and alert the human owner.
- Duplicate delivery: idempotency key prevents duplicate side effects. Since agents are advisory-only, all future side-effect tools must additionally enforce server-side idempotency.
- Partial completion: checkpoint task progress and resume from the last verified checkpoint; do not assume an interrupted model call completed.
- Supervisor outage: hard policy checks, permission denial, audit capture and human escalation continue independently. Advisory monitoring may be delayed; enforcement must not.
- Audit store unavailable: fail closed for privileged or externally consequential operations; buffer only bounded, encrypted, non-secret operational telemetry where explicitly approved.

No failover is permitted to a less-qualified agent, broader permission set, or unapproved provider.

## 5. Oversight supervisor boundary

The supervisor may inspect agent registry metadata, task traces, evidence references, evaluation results and policy-decision logs. It may produce alerts, risk assessments and suspension recommendations.

It cannot:
- grant or expand permissions;
- approve its own status or another agent's activation;
- waive mandatory policy checks;
- publish content, contact customers, spend funds, or alter business records;
- delete or rewrite audit history;
- become a mandatory synchronous dependency for every task.

Predefined technical circuit breakers may quarantine an agent version when objective limits are crossed. Reinstatement requires a human approval record and successful re-test.

## 6. Data and audit retention

Retirement/de-registration removes an agent from routing, not from historical evidence. Preserve version manifests, approvals, task references, audit events and report digests under an approved retention schedule. Deletion of personal or regulated data must follow the applicable retention and deletion policy without erasing required non-personal audit integrity records. Never log secrets or raw sensitive customer content.

## 7. Minimum version contract

Each agent version must declare:
- stable logical agent ID and immutable version;
- input/output schema and compatibility version;
- purpose, owner and supported task classes;
- permitted tools and data scopes;
- prohibited actions and human approval gates;
- provider/model adapter and configuration digest;
- timeout, retry, concurrency and cost limits;
- evaluation suite/version and acceptance evidence;
- rollback target and deprecation date.

## 8. Release gates and tests

Before production worker orchestration is enabled, demonstrate:
1. idempotent registration and immutable version history;
2. concurrent lifecycle updates cannot overwrite each other;
3. retired versions cannot be reactivated;
4. replacement canary and rollback preserve task ownership and audit continuity;
5. worker/provider outage does not block unrelated agents;
6. no task is routed to an incompatible or broader-permission substitute;
7. supervisor outage does not disable policy enforcement;
8. circuit breaker and human reinstatement work as specified;
9. retries do not duplicate side effects;
10. audit retention survives worker replacement and agent retirement.

## 9. Current implementation truth

The current Agent Runtime remains a SQLite-backed registry/lifecycle control plane, with all 17 roles seeded in Draft. A colocated advisory worker and process supervisor are now implemented behind the explicit EGID_WORKER_ENABLED=false-by-default switch. The worker supports atomic task claims, SQLite leases, heartbeats, stale-lease fencing, bounded exponential retries, dead-letter routing, a provider-pool closed/open/half-open circuit breaker, and mandatory manager review. Role-specific prompt profiles define mission, deliverables and boundaries, but the execution adapter is the shared four-provider advisory review engine; the 17 roles are not yet 17 independent specialist runtimes. The Frappe operations page exposes worker health and manager-authorized task substitution.

Task creation now supports caller-supplied idempotency keys and rejects reuse with a different payload. Still missing before production: external runtime/Frappe deployment, persistent-volume provisioning and restore drills, provider credentials and data-processing review, real human identities, external tamper-resistant audit shipping, immutable agent-version manifests, independent per-agent worker pools, automatic cross-agent substitution, staged canary cutover/rollback, and broad failure-injection proving that unrelated roles continue during isolated failures. The process supervisor is a colocated process manager, not an independent highly available control plane. This document remains the binding design target and does not claim that production infrastructure is live.

The registry currently adds these Draft roles: Research, Reverse Engineering and Growth Intelligence; Reverse Engineering and Applied Research; Market and Competitor Intelligence; SEO Intelligence; Marketing and Growth; AI Governance and Oversight Supervisor.

## 10. Delivery sequence

1. Harden registry with immutable version records, optimistic concurrency and lifecycle audit integrity.
2. Add explicit task-data classification and stronger durable queue transaction guarantees beyond the current SQLite MVP.
3. Add a policy gateway independent of agent/supervisor availability and isolate failure domains per role/provider.
4. Add truly independent specialist worker adapters beyond the current shared four-provider review engine.
5. Implement pre-authorized automatic substitute selection, compatibility checks, staged canary routing and rollback.
6. Add external audit shipping, backup/restore drills and independent oversight alerts.
7. Run broad failure-injection and recovery tests before any production activation.

All new roles remain Draft/advisory-only until their individual evidence and human approval gates pass.
