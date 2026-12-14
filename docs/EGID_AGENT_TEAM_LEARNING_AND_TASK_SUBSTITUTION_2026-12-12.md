# EGID Agent Team Learning, Cross-Coverage and Task Substitution Policy

**Date:** 12 December 2026  
**Status:** Operational design + advisory task-ledger MVP; production worker execution is not enabled  
**Scope:** EGID0 only. EGID1 and `main` are out of scope.

## 1. Objective

EGID agents must understand the functions, responsibilities, inputs, outputs, dependencies, capability boundaries and escalation paths of the full internal team. A task should not become stranded because its preferred agent is unavailable. A qualified and already-authorized substitute may be assigned to cover it, with complete attribution.

## 2. Team learning model

The shared team knowledge base consists of:
- a versioned role catalogue: purpose, duties, supported task classes, dependencies and escalation triggers;
- capability contracts mapping task types to the minimum skill required;
- approved playbooks, schemas, examples and quality checklists;
- anonymized task outcomes and reviewer feedback, with provenance and version;
- a change log recording who approved capability or playbook changes and when.

Learning is controlled, not self-authorizing:
- agents may retrieve and summarize approved team playbooks and learn workflow context;
- agents may propose a new capability or correction, but cannot add it to their own capability contract;
- capability changes require tests, a human reviewer and a new catalogue version;
- no raw customer/employee private data is used as shared training material; use minimized, access-controlled and, where possible, de-identified examples;
- one agent's output is not automatically treated as ground truth. Preserve source references, uncertainty and reviewer corrections.

## 3. Substitution and delegation rules

A substitute may receive a task only when all conditions hold:
1. the candidate is in Active lifecycle state (not Draft, Testing, Paused, Maintenance or Retired);
2. its approved capability contract includes the task's required capability;
3. its permission scope is equal to or narrower than the original task's scope;
4. required source access and data classification are authorized;
5. task input/output schema is compatible;
6. the task is not a prohibited or human-only action;
7. the assignment is recorded by an authorized human/task orchestrator.

Preferred routing order:
1. original agent/version if healthy and available;
2. explicitly designated, compatible substitute;
3. another Active candidate meeting the same capability and permission contract;
4. durable queue / human review if no eligible substitute exists.

A failed agent may not assign work to itself through another identity, grant substitute permissions, or choose a broader-privilege agent. The governance supervisor can recommend a substitute but cannot authorize the assignment or bypass policy. Emergency failover does not remove human approval gates.

## 4. Task attribution and audit record

Every task record must retain:
- immutable task ID and task type;
- title, bounded brief, requester and original/preferred agent;
- actual assigned agent and version;
- substitute-for agent and explicit reason for reassignment;
- assignment actor and authorization reference;
- created, assigned, started, paused, resumed and completed/failed timestamps;
- status transitions and retry/attempt number;
- required capability and policy decision reference;
- source/evidence references, result summary and quality/reviewer outcome;
- human reviewer/approver and decision timestamp where applicable.

Timestamps are stored in UTC using ISO-8601. Reports display Cairo local time (`Africa/Cairo`) while retaining the UTC source value. Each assignment and state transition creates a separate audit event; do not overwrite earlier attribution. A replacement agent is credited for the work it actually performed, while the original agent remains recorded as the preferred owner/request origin.

## 5. Performance reporting

Report performance by task class and period, not by simplistic agent rankings. Include:
- eligible/assigned/completed/failed/reassigned counts;
- completion and failure rates with denominators and sample size;
- time to assignment, active processing duration and end-to-end elapsed time;
- first-pass acceptance, reviewer correction/rework and evidence completeness;
- substitution frequency and reason;
- policy violations, escalations and unresolved tasks;
- cost/latency only where reliable provider telemetry exists.

Separate original ownership from actual execution. A task reassigned to a substitute must not be counted as completed by the unavailable agent. Human review is required before consequential performance or staffing decisions. Do not use keystrokes, online presence, message counts or hidden surveillance as performance proxies.

## 6. Human and safety boundaries

The current EGID agent roles remain internal and advisory. They do not directly contact customers, publish, spend, change financial settings, approve experts/assets, alter production records or make business decisions. Human-only tasks remain in review queues. A substitute inherits the task brief, not the original agent's identity or permissions.

## 7. MVP implementation status

The Agent Runtime now includes:
- a curated 17-role capability catalogue;
- persistent task and assignment-event tables in the existing private SQLite audit database;
- task creation, eligible-agent discovery, explicit assignment/substitution, state updates and task history;
- checks that only Active agents with the required capability can be assigned;
- UTC timestamps and event-level attribution.

This is a coordination and audit MVP only. It does not start model workers, detect real provider outages, execute automatic failover, guarantee immutable/tamper-proof storage, or connect live operational data sources. Task assignment is an explicit admin-controlled record; worker execution and autonomous dispatch remain disabled. SQLite needs a persistent private volume and external audit shipping before production use.

## 8. Acceptance tests and release gates

- role catalogue includes all registered agents and denies self-granted capabilities;
- Draft/Paused/Retired agents cannot receive tasks;
- incompatible agents cannot receive tasks;
- eligible substitute can be assigned after primary failure;
- reassignment preserves original owner, actual executor, reason and timestamps;
- every assignment/status transition is separately auditable;
- completion requires a result summary and reviewer evidence where required;
- duplicate task submission and concurrent assignment are addressed before worker execution;
- no substitution broadens permissions or bypasses human approval;
- failure injection confirms unrelated agents and policy enforcement continue.

No agent is activated by this policy or code change. Human lifecycle approvals remain mandatory.
