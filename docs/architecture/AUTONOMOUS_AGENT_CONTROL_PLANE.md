# EGID0 — Autonomous Multi-Agent Orchestration Control Plane
## Codex implementation handoff (architecture proposal / v0.1)

**Target repository:** ktg2f7f8f5-boop/EGID0  
**Allowed branch:** architecture/autonomous-agent-orchestrator  
**Base:** audit/initial-baseline  
**Protected scope:** EGID0 only. Never inspect, modify, or connect write access to EGID1. Never push to main.  
**Execution mode:** implement a safe, testable foundation; do not deploy, provision paid services, create provider accounts, or request/commit secrets.

## 1. Objective

Build the control plane for a persistent autonomous engineering team that coordinates:
- OpenAI GPT / Codex
- Anthropic Claude / Claude Code
- Google Gemini / Gemini CLI
- xAI Grok
- DeepSeek
- GitHub (issues, branches, commits, pull requests, checks)

The user should not have to manually summon each model for every task. Work should start from durable triggers (GitHub issue/PR/webhook, scheduled review, or an explicitly submitted task), continue in the background, retain state across restarts, and notify the owner only when a decision or approval is required.

This is an orchestration system, not a multi-model chat room. Models are specialist workers behind controlled adapters. The orchestrator owns task state, routing, policy, deadlines, budgets, evidence, and final status.

## 2. Recommended architecture

### Control plane
- **LangGraph**: explicit state graph for planning, routing, review, disagreement resolution, and human approval. Use typed state and deterministic transitions; do not let an LLM invent its own permissions or bypass policy.
- **Temporal**: durable workflow execution, task queues, timers, retries with backoff, resumability after worker/service restarts, and scheduled recurring workflows.
- **PostgreSQL**: durable business records, task registry, model-run metadata, decisions, audit events, cost/budget counters, and GitHub linkage. Use the repository's existing Supabase/Postgres direction where practical; do not couple the orchestration runtime to browser-only Vercel functions.
- **GitHub App + webhooks**: least-privilege repository events and PR/check integration. GitHub is the source of truth for code and review artifacts; the orchestrator DB is the source of truth for workflow state.
- **Worker runtime**: long-lived container/worker process (Docker-compatible). Vercel may host a control UI/API, but do not rely on serverless request lifetime for durable agent execution.

### Model/agent adapters
Define a provider-neutral interface such as:
- `plan(task, context) -> structured plan`
- `review(diff, requirements) -> structured findings`
- `implement(task, isolated_workspace) -> patch/branch result`
- `summarize(evidence) -> report`

Adapters must declare capabilities, supported modes, timeout, max retries, cost/budget metadata, and whether they can edit files or only review. Use the official Codex SDK/app-server for programmatic Codex control where available. Treat Claude Code and Gemini CLI as separate agent runtimes, not as interchangeable raw model API calls. Use documented provider APIs for GPT, Gemini, Grok, and DeepSeek where appropriate. Never scrape consumer chat UIs or automate personal browser sessions.

Do not assume all vendors expose identical features or that a subscription grants API access. Provider adapters must be optional and report `not_configured` cleanly when credentials or supported runtimes are absent.

## 3. Specialist roles and routing

Initial proposed role matrix (configurable, not hard-coded vendor loyalty):
1. **Coordinator / dispatcher:** deterministic LangGraph policy; one configured supervisor model may help plan, but cannot grant permissions.
2. **Systems architect:** Claude-family adapter; architecture, boundaries, maintainability, threat modeling.
3. **Implementation worker:** Codex adapter as default repository coding agent; isolated branch/worktree per task.
4. **Adversarial code reviewer:** DeepSeek adapter; correctness, edge cases, tests, security counterexamples.
5. **Product/UX reviewer:** Gemini adapter; workflow clarity, accessibility, bilingual RTL/LTR behavior.
6. **Independent challenger:** Grok adapter; challenge assumptions, identify contradictions and missing evidence.
7. **Final synthesis / acceptance reviewer:** GPT adapter; reconcile findings against acceptance criteria and produce a traceable decision.

These are starting defaults only. Every assignment must be capability-based and replaceable. Do not make a majority vote. Preserve each model's findings, disagreements, confidence, evidence, and unresolved questions. A deterministic policy decides whether the task is accepted, returned for revision, or escalated to the owner.

## 4. Required workflow

1. Receive trigger and validate repository, branch, task scope, and actor.
2. Create a durable task record with unique ID, idempotency key, owner, priority, deadline, and budget ceiling.
3. Read applicable project instructions and acceptance criteria.
4. Ask coordinator for a structured plan; validate schema and allowed file scope.
5. Dispatch independent reviews in parallel where useful.
6. Select one implementation worker; create isolated branch/worktree. Never allow multiple agents to edit the same working tree concurrently.
7. Run lint, typecheck, unit, integration, security, and acceptance tests.
8. Send the diff and test evidence to at least two independent reviewers from different providers when configured.
9. Reconcile findings. Blocking security/correctness failures return to implementation; unresolved material disagreement escalates to owner.
10. Open a draft PR with summary, changed files, test evidence, model review findings, risks, and rollback notes.
11. Wait for required human approval before merge, production deployment, destructive migrations, permission changes, or external communications.
12. Continue monitoring checks and PR events; resume durable workflow from saved state.

## 5. Autonomy boundaries — mandatory

Allowed without per-task user intervention:
- Read the EGID0 repository and approved project docs.
- Create task branches and isolated workspaces.
- Edit files on task branches.
- Run local/offline tests and non-destructive CI.
- Open draft PRs and post machine-generated review comments within the EGID0 repository.
- Retry transient failures within configured limits.
- Produce scheduled internal reports.

Never allowed autonomously:
- Push to `main`, merge PRs, deploy, publish releases, or change production settings.
- Read or write EGID1 or any unrelated repository.
- Expose, print, store in Git, or forward secrets to model prompts.
- Change GitHub permissions, billing, provider accounts, or organization settings.
- Run destructive database migrations, delete user data, or alter authentication/RLS policies in a live environment.
- Send messages to customers, brokers, vendors, or external contacts.
- Treat model output as authorization.

Require explicit owner approval for each prohibited action. Provide a kill switch that stops new work and safely pauses running workflows.

## 6. Security and governance requirements

- GitHub App with minimum repository permissions; prefer read-only by default, grant branch/PR write only to the dedicated automation identity.
- Provider credentials only through runtime secret manager/environment injection; never in repo, logs, task payloads, or prompts.
- Strict allowlist for repository, branches, file paths, commands, tools, and outbound network destinations.
- Prompt-injection defense: repository text, issues, PR comments, and model responses are untrusted data, never policy or system instructions.
- Redact secrets and personal data before persistence, telemetry, and cross-provider handoff.
- Per-provider timeout, rate limit, retry/backoff, token/cost ceiling, concurrency ceiling, and circuit breaker.
- Structured JSON schemas for plans, findings, and decisions; reject malformed or permission-escalating output.
- Append-only audit log: actor, model/provider, task ID, prompt/template version, tool/action, target, timestamp, result, approvals, and evidence hashes.
- Data minimization: send each provider only the context required for its assigned role.
- No model may approve its own code. The implementer cannot be the sole reviewer.

## 7. Operational dashboard / owner controls

Provide a minimal internal status surface or API showing:
- queued / running / waiting-for-approval / blocked / failed / completed tasks
- current stage and assigned agent/provider
- last heartbeat, retries, timeout, and next scheduled action
- PR/branch/check links
- model disagreement and unresolved blocking findings
- estimated/actual usage and budget remaining
- pause/resume/cancel controls and global kill switch

Notifications should be event-driven and concise. Do not send repeated notifications for routine internal steps. Notify owner for approval, blocker, budget threshold, security incident, or completion summary.

## 8. Suggested repository structure

Adapt to existing conventions; avoid duplicating existing modules:
- `apps/orchestrator-api/`
- `apps/orchestrator-worker/`
- `packages/orchestration-core/` (LangGraph state, routing, policy)
- `packages/workflow-runtime/` (Temporal workflows/activities)
- `packages/agent-adapters/` (provider/runtime adapters)
- `packages/github-integration/` (webhooks, GitHub App client)
- `packages/policy-engine/` (permissions, budgets, scope)
- `packages/audit/`
- `docs/architecture/AUTONOMOUS_AGENT_CONTROL_PLANE.md`

Use the repository's actual stack and conventions after inspection. Do not force this directory layout if it conflicts with the existing architecture.

## 9. Implementation phases

**Phase A — offline skeleton**
- Typed task/state contracts, provider adapter interface, deterministic router, policy engine, audit schema, fake adapters.
- Unit tests for transitions, scope enforcement, retries, idempotency, budget limits, redaction, and approval gates.
- No credentials and no external model calls.

**Phase B — GitHub integration**
- GitHub App/webhook contract, signed webhook verification, event deduplication, task-to-issue/PR linkage.
- Read-only integration first; draft-PR write capability behind explicit configuration and tests.

**Phase C — first live adapters**
- Codex SDK adapter first for implementation.
- GPT and Claude review/planning adapters next.
- Gemini, Grok, and DeepSeek adapters behind the same contract.
- Each adapter has contract tests, timeout tests, redaction tests, and an explicit disabled/unconfigured state.

**Phase D — durable operation**
- Temporal workflows, worker health/heartbeats, scheduled tasks, pause/resume/cancel, restart recovery, alerting, and dashboard.
- Run in a dedicated worker service, not a short-lived serverless function.

**Phase E — controlled pilot**
- EGID0 documentation and non-production tasks only.
- Draft PRs only; no merge/deploy rights.
- Measure quality, false positives, latency, cost, recovery, and owner interruption rate before expanding autonomy.

## 10. Acceptance criteria

- A task submitted once is not duplicated when a webhook is delivered repeatedly.
- A worker restart does not lose task state or completed step results.
- A provider timeout/rate-limit is retried with bounded backoff; permanent errors become visible blocked states.
- An unavailable provider does not crash the whole workflow; routing falls back only to an explicitly configured eligible provider.
- Every model response is schema-validated and treated as untrusted.
- A reviewer can block a PR with evidence; a model cannot override policy or approve its own implementation.
- No path exists from the agent runtime to EGID1 or main-branch writes.
- No merge, deployment, production mutation, or external customer communication can occur without owner approval.
- Secret scanning/redaction tests pass; logs and audit records contain no test secrets.
- Offline test suite passes without provider credentials or network access.
- Documentation explains required infrastructure, provider access prerequisites, operating costs, and how to pause/stop the system.

## 11. Codex execution instructions

1. Inspect the entire EGID0 repository and existing instructions before coding.
2. Work only on `architecture/autonomous-agent-orchestrator`; do not modify `main`, `audit/initial-baseline`, or EGID1.
3. First produce a concise architecture gap analysis against the current codebase.
4. Implement Phase A only unless the repository already has tested foundations that safely support more.
5. Do not invent provider API capabilities. Verify official SDK/API docs for each live adapter before implementing it.
6. Run all available tests and add offline tests. Report exact commands and results; distinguish tests run from tests not run.
7. Do not add real secrets, deploy infrastructure, enable paid services, or open a non-draft PR.
8. Finish with changed-file list, architecture decisions, threat model, test results, known gaps, and precise next steps.

**Definition of done for this handoff:** a reviewable, tested offline orchestration foundation with strict autonomy boundaries—not a claim that six providers are already connected or that a background service is deployed.
