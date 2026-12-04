# EGID0 — Agent Distribution, Integration & Merge Governance
# خطة توزيع الوكلاء والتكامل والدمج

**Status:** Owner-authorized architecture baseline; runtime provisioning pending  
**Scope:** EGID0 only. EGID1 is out of scope and must not be accessed.  
**Working branch:** `audit/initial-baseline`  
**Decision authority:** Project owner only

## 1. Binding architecture decisions

1. LangGraph is the single deterministic workflow coordinator. It owns task state, routing, retries, timeouts, checkpoints, and approval pauses.
2. LiteLLM is the provider gateway. It routes requests and records usage; it does not adjudicate findings or grant permissions.
3. GPT, Gemini, Grok, Claude, and DeepSeek are independent specialist reviewers. They do not communicate directly, delegate tools to one another, vote, or approve changes.
4. Codex and Claude Code are implementation workers only in a later, explicitly enabled phase. Their first permitted output is a patch/draft in an isolated workspace. They do not push, merge, deploy, or access production.
5. The Quality & Governance role is independent of the implementation worker and checks evidence, tests, scope, and security.
6. The owner alone approves changes to the baseline, GitHub write actions, merges, production configuration, and releases.
7. EGID1 is never added to an allowlist, credential scope, workflow input, test fixture, or provider context.

## 2. Logical agents and ownership

| Logical agent | Primary responsibility | Initial operating mode | Forbidden |
|---|---|---|---|
| Orchestrator | Deterministic workflow state, routing, retries, approval checkpoints | Service control plane | Model-driven permission changes or autonomous approval |
| GPT reviewer | Neutral synthesis, requirement traceability, structured summaries | Read-only review | Final approval |
| Claude reviewer | Architecture, code structure, infrastructure and maintainability review | Read-only review | Direct repository writes |
| DeepSeek reviewer | Logic, urgent priorities, edge cases, contradiction and failure analysis | Read-only review | Direct repository writes |
| Grok reviewer | UX clarity, visual consistency, usability and product presentation | Read-only review | Direct repository writes |
| Gemini reviewer | Alternative approaches, coverage, completeness and scenario review | Read-only review | Direct repository writes |
| Research Analyst | Evidence gathering and source provenance | Read-only | Publication or customer contact |
| Project & Workflow Analyst | Approved requirement decomposition, dependencies and milestones | Draft-only | Silent scope changes |
| Quality & Governance Auditor | Independent tests, evidence and policy verification | Read-only; isolated test runner only | Self-certification |
| Codex implementation worker | Implement owner-approved work package in disposable branch/workspace | Disabled in foundation; draft patch in later phase | Push, merge, deploy, production credentials |
| Claude Code implementation worker | Independent implementation/review option for approved engineering tasks | Disabled in foundation; draft patch in later phase | Push, merge, deploy, production credentials |

Logical roles are workflow identities. Their presence in this document does not mean provider accounts, model APIs, Codex, Claude Code, or persistent services are connected.

## 3. Provider distribution by task class

Routing is task-specific and non-exclusive. A task can receive multiple independent reviews, but no provider's response is treated as a vote.

| Task class | First specialist review | Independent challenge | Additional perspective | Integrator |
|---|---|---|---|---|
| Architecture / infrastructure | Claude | DeepSeek | GPT + Gemini | Deterministic orchestrator creates comparison |
| Security / authorization | Claude | DeepSeek | GPT; Quality Auditor checks evidence | Quality Auditor + owner |
| Business logic / workflows | DeepSeek | Claude | Gemini + GPT | Project Analyst |
| UX / visual system | Grok | Gemini | Claude for feasibility; GPT for requirement traceability | Project Analyst |
| Research / external evidence | Gemini | DeepSeek | GPT; Claude checks source traceability | Research Analyst |
| Test strategy / acceptance | Quality Auditor | Claude + DeepSeek | GPT for coverage gaps | Quality Auditor |
| Cross-module integration | Claude | DeepSeek | Gemini + GPT + Grok where UX is affected | Orchestrator records dependencies |

Provider order is a routing preference, not a quality ranking. Before activation, benchmark each exact model/version against the EGID0 synthetic evaluation suite and update the registry based on measured results, cost, latency, context limits, and data terms.

## 4. Standard task lifecycle

1. **Intake:** create task ID, objective, approved requirement reference, risk class, scope, exclusions, acceptance criteria, deadline, and owner.
2. **Pin source:** resolve EGID0 repository + authorized branch + immutable commit SHA. Reject `main`, unknown repositories, and any EGID1 reference.
3. **Classify data:** exclude secrets, credentials, customer records, personal data, production database dumps, and files outside the allowlist.
4. **Plan:** Project Analyst drafts work packages and dependencies; coordinator validates schema and policy.
5. **Review independently:** route bounded prompts to the selected model reviewers in parallel. Each receives the same sanitized snapshot and identical task contract.
6. **Normalize:** validate structured output; preserve source references, confidence, assumptions, unknowns, and disagreements.
7. **Verify:** Quality Auditor checks evidence and runs only approved deterministic checks in the disposable runner.
8. **Adjudicate:** disputed or high-impact claims receive an independent targeted review. The system records why evidence supports or fails to support each claim. No majority vote.
9. **Prepare change:** only after owner authorization, an implementation worker may create a patch in a disposable workspace. The patch is not a commit or merge.
10. **Review patch:** run tests, inspect complete diff, scan secrets/dependencies, and obtain independent Quality review.
11. **Owner checkpoint:** present exact diff, test evidence, risks, unresolved disagreements, and rollback plan. Wait for explicit approval.
12. **Merge / release:** a human with owner-authorized GitHub permissions performs the merge or release. This is outside autonomous agent authority.
13. **Close:** retain immutable run metadata, report hash, approvals, test evidence, and final commit reference.

## 5. Integration contracts

### 5.1 Orchestrator ↔ provider gateway
- Coordinator sends only task-scoped, redacted inputs.
- Gateway uses server-side secret references; keys never enter workflow state, prompts, logs, or Git.
- Each request has a timeout, token/cost budget, retry limit, model alias, provider/model version, and correlation ID.
- Provider failure is recorded independently; other reviewers continue unless the task's policy explicitly requires a minimum evidence source.
- Gateway output is untrusted data and cannot invoke tools or change routing permissions.

### 5.2 Orchestrator ↔ GitHub
Foundation phase: read-only, EGID0-only, immutable snapshot access.  
Later phase: draft artifact/branch permissions require a separate owner-approved GitHub App capability and isolated identity. Merge, Actions write, secrets access, administration, and deployment remain unavailable to agents.

### 5.3 Orchestrator ↔ test runner
- Runner receives a pinned source archive and an allowlisted command set.
- No production Supabase connection, service-role key, GitHub write credential, host socket, or unrestricted network.
- Each command records image digest, command, exit code, duration, and redacted output.
- Workspace is destroyed after the run; only approved reports and logs persist.

### 5.4 Orchestrator ↔ Codex / Claude Code
These tools are not interchangeable with provider API keys. Their availability, account entitlement, and workspace integration must be verified separately. Until then, the integration point is a documented patch handoff: approved task brief → isolated implementation → patch artifact → independent review → owner approval. No claim of live connection is permitted.

## 6. Merge policy — mandatory gates

| Gate | Required evidence | Failure outcome |
|---|---|---|
| G0 Scope | EGID0 repository, allowed branch, pinned SHA, no EGID1 | Reject task |
| G1 Requirements | Approved requirement IDs and acceptance criteria | Return to planning |
| G2 Evidence | Traceable claims and source references | Mark unverified / request evidence |
| G3 Security | Secret/PII screening, least privilege, threat review | Stop and escalate |
| G4 Tests | Actual command, exit code, test output, runner identity | No merge recommendation |
| G5 Independent review | Quality Auditor review and unresolved findings disclosed | Block |
| G6 Diff review | Full patch, dependency and migration impact, rollback plan | Block |
| G7 Owner approval | Explicit approval tied to exact commit SHA and diff | No write action |
| G8 Human merge | Owner-authorized human action; protected branch rules | No merge |
| G9 Release | Separate release approval, production checks, rollback readiness | No deployment |

A reviewer cannot approve its own output. The implementation worker cannot approve its patch. Passing tests do not override a security hard-fail or owner rejection.

## 7. Disagreement and confidence protocol

- Preserve each provider's original normalized findings and the consolidated view.
- Distinguish agreement, partial overlap, contradiction, and non-comparable opinions.
- Never hide a minority finding because other providers did not mention it.
- Confidence is evidence-based and calibrated against benchmarks; it is not calculated from the number of models that agree.
- A critical/high finding remains open until independently disproven or explicitly accepted by the owner with documented risk.
- If evidence is insufficient, state "unverified" rather than guessing.

## 8. Failure, retry and circuit-breaker rules

- Provider timeout/error: record it, retry only within configured bounds, continue independent reviewers.
- Invalid schema: one bounded repair request; otherwise mark output invalid.
- Repeated provider failure: open a circuit breaker and require operator review before retry.
- Runner failure: preserve safe logs and stop that test stage; do not infer pass/fail of unexecuted tests.
- Secret/PII detection: quarantine the affected payload, stop onward transmission, record a redacted incident.
- Scope violation or attempted unauthorized tool action: terminate the run and suspend the capability.
- Coordinator/database outage: fail closed; no queued write action may execute after recovery without re-checking approval.

## 9. Versioned records and audit trail

Every run records: run/task IDs, owner, repository, branch, commit SHA, policy version, workflow version, prompt-template version, model/provider/version, knowledge-pack version, tool allowlist, input/output hashes, test commands and exit codes, disagreements, findings, approvals, timestamps, and final disposition. Secrets and raw customer data are never audit payload fields.

## 10. Rollout phases

- **Foundation (now):** role contracts, provider routing templates, schemas, policy guardrails, synthetic tests, and owner checklist. No live credentials or runtime claims.
- **Private infrastructure:** provision isolated server, secret manager, LangGraph, LiteLLM, workflow store, monitoring, and backup/restore.
- **Read-only integration:** connect providers and GitHub read-only; run synthetic benchmarks and scoped repository audits.
- **Draft implementation pilot:** enable Codex/Claude Code patch generation in disposable workspaces only after separate owner approval; no direct GitHub writes.
- **Human-controlled merge pilot:** owner reviews and merges manually; measure quality and rollback readiness.
- **Production operations:** separate explicit release decision after security, privacy, reliability, and recovery gates pass.

## 11. Owner decisions still required before live activation

1. Select the private server/hosting provider and region.
2. Confirm the provider API accounts, billing caps, data-retention settings, and exact model IDs.
3. Create a dedicated EGID0-only, read-only GitHub App.
4. Select the secret manager and private dashboard access method.
5. Approve dependency and container-image versions after supply-chain review.
6. Approve whether Codex and Claude Code enter the draft-only implementation pilot.
7. Approve each agent capability separately after benchmark results.

No passwords, API keys, GitHub private keys, or recovery codes should be sent through chat or committed to the repository.
