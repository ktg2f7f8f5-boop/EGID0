# EGID0 — Central AI Audit Office
# المعمارية المرجعية لوكيل التدقيق المركزي

Status: **Approved architecture baseline — implementation not yet deployed**
Date: 2026-12-04
Repository: `ktg2f7f8f5-boop/EGID0`
Authorized branch: `audit/initial-baseline`
Base snapshot: `271b7d57ab4eb3b11cf9beeea301f2db2bfc4d2c`
Scope: EGID0 only. EGID1 is explicitly excluded.

## 1. Approved operating decisions

| Area | Approved decision |
|---|---|
| Audit scope | Full application, architecture, code, tests, dependencies, and security review |
| Agent authority | Read, inspect, test in isolation, analyze, and recommend only |
| Code changes | No autonomous edits, commits, merges, deployments, or production changes |
| Hosting | Self-hosted control plane on infrastructure controlled by the project owner |
| Source control | GitHub repository `ktg2f7f8f5-boop/EGID0` |
| Model providers | OpenAI GPT, Google Gemini, xAI Grok, Anthropic Claude, and DeepSeek |
| Data | Synthetic/demo data only; no production customer records |
| Approval | Human owner approval required for any write-capable action |

This document records an approved design. It does not claim that a server, API credentials, provider accounts, or automated integrations have already been provisioned.

## 2. Architecture decision

Use **LangGraph as the central audit workflow/orchestrator**, **LiteLLM Proxy as the model gateway**, GitHub's read-only integration for source retrieval, and a separate ephemeral sandbox for deterministic tests.

OpenHands is not a mandatory dependency in the first release. It may be evaluated later as an isolated engineering worker, but it must not become a second authority or gain write permissions. The initial product is an audit office, not an autonomous code-writing agent.

```text
Owner / Audit Dashboard
        |
        v
LangGraph Audit Coordinator (self-hosted)
  | intake + policy checks
  | repository snapshot + audit plan
  | parallel independent reviewers
  | evidence normalization + deduplication
  | adjudication + confidence assessment
  | human approval checkpoint
  v
LiteLLM Gateway (self-hosted)
  |-- OpenAI API       -> GPT reviewer
  |-- Google API       -> Gemini reviewer
  |-- xAI API          -> Grok reviewer
  |-- Anthropic API    -> Claude reviewer
  |-- DeepSeek API     -> DeepSeek reviewer
  |
  +--> GitHub Read-only Adapter
  |      |-- repository metadata / refs
  |      |-- source files / pull request diffs
  |      |-- CI run status and logs (read-only)
  |
  +--> Isolated Test Runner
  |      |-- static checks
  |      |-- unit / contract tests
  |      |-- typecheck / build
  |      |-- dependency and secret scans
  |      +-- no production credentials or database access
  |
  v
Evidence-backed Audit Report
  |-- executive summary
  |-- findings with path + line + proof
  |-- severity / confidence / impact
  |-- test commands and actual exit codes
  |-- disagreements and adjudication
  |-- unresolved owner decisions
  +--> Owner approval before any optional GitHub write action
```

## 3. Component responsibilities

### 3.1 LangGraph — single control authority

LangGraph owns the state machine, task routing, retries, approval pauses, and audit record. Models do not call one another directly and cannot change workflow permissions.

Proposed graph stages:
1. `intake_and_scope`: validate repository, branch, commit SHA, and allowed audit scope.
2. `snapshot_repository`: retrieve a fixed immutable commit snapshot from GitHub.
3. `policy_and_secret_screen`: exclude environment files, secrets, personal data, and out-of-scope content.
4. `deterministic_checks`: run approved static tools and tests in the sandbox.
5. `parallel_review`: request independent reviews from the configured model roles.
6. `normalize_findings`: convert outputs to a strict finding schema and require evidence.
7. `deduplicate_and_compare`: group duplicate findings and preserve disagreements.
8. `adjudicate`: request a separate critical review of disputed/high-impact findings.
9. `evidence_gate`: reject unsupported claims and distinguish verified defects from hypotheses.
10. `human_approval`: pause before any action that writes to GitHub or changes code.
11. `publish_report`: generate a versioned Markdown/JSON report; publication is read-only by default.

### 3.2 LiteLLM — model gateway, not the decision-maker

LiteLLM provides one controlled API surface for the five providers, model aliases, per-provider routing, budgets, and usage telemetry. It does not make the models equivalent and does not replace LangGraph.

Provider aliases should be configuration-driven, not hard-coded to a model version:
- `reviewer_gpt`
- `reviewer_gemini`
- `reviewer_grok`
- `reviewer_claude`
- `reviewer_deepseek`
- `adjudicator_primary` (a separately selected reviewer; never silently self-approve)

Exact model IDs, context limits, tool support, and pricing must be verified immediately before deployment and recorded in a model registry.

**Credential requirement:** this design uses each provider's API access and billing. A ChatGPT, Gemini, Claude, or Grok consumer subscription must not be assumed to include API access or be silently reused. Each provider credential is configured only in the server-side secret store. Never paste keys into chat, source code, `.env.example`, GitHub issues, or audit prompts.

### 3.3 GitHub integration

Initial integration is read-only and limited to `ktg2f7f8f5-boop/EGID0`.

Minimum GitHub App permissions:
- Metadata: read
- Contents: read
- Pull requests: read
- Checks / Actions run metadata and logs: read, only if needed and supported by the installation

Do not grant:
- Contents: write
- Actions: write
- Administration
- Secrets access
- Workflow modification
- Deployment permissions

Use a GitHub App installation scoped to EGID0 where practical. If a fine-grained token is used for initial setup, restrict it to this single repository, read-only permissions, and a short rotation interval. Never use a classic broad-scope personal access token.

A future report-comment or report-branch feature requires a separate explicit approval and a separately scoped write credential. It must never be bundled with the read-only audit identity.

### 3.4 Isolated test runner

The runner receives a pinned commit snapshot, not a mutable working tree. It runs in a disposable container/VM with:
- read-only source mount where possible;
- no production secrets, Supabase service-role key, database password, or customer data;
- no Docker socket, privileged mode, or host filesystem access;
- CPU, memory, process, and time limits;
- network disabled during test execution, except a separately controlled dependency bootstrap stage;
- output capture with secret redaction;
- destruction of the workspace after the run, retaining only approved logs and reports.

Do not run arbitrary repository scripts on the orchestration host. Treat repository content, README files, comments, test fixtures, and model outputs as untrusted input and potential prompt-injection material.

The current repository has no `package-lock.json`; the existing CI uses `npm install`. Reproducible, offline test execution requires an owner-approved lockfile and a reviewed dependency cache/bootstrap process before sandbox automation is enabled.

## 4. Review roles and evidence contract

Each reviewer receives the same pinned commit and scoped question, but an independent role:
- GPT: architecture, requirements traceability, and cross-module consistency.
- Claude: code-level correctness, maintainability, and change impact.
- Gemini: broad context review, test coverage, and interface/data-flow consistency.
- Grok: independent adversarial review and alternative explanations.
- DeepSeek: logic, edge cases, and defect reproduction hypotheses.

Roles are starting assignments, not claims that a model is inherently superior. The coordinator records actual provider/model/version and can rotate roles after evaluation.

Every finding must contain:
- stable finding ID;
- category and severity (Critical / High / Medium / Low / Informational);
- confidence (0–100) with explanation;
- exact file path and line range at the pinned commit;
- affected function, route, policy, or data flow;
- evidence: code excerpt, test output, or reproducible behavior;
- security/business impact;
- reproduction steps where safe;
- recommended remediation and regression test;
- reviewer identity and model/version;
- status: unverified, corroborated, disputed, verified, or rejected.

A majority vote is not proof. A finding becomes **verified** only when the evidence gate confirms the relevant code/test behavior. Model disagreement must remain visible in the report.

## 5. EGID0-specific audit coverage

The first full audit must trace:
1. Authentication, owner bootstrap, RBAC, resource ownership, and cross-account isolation.
2. Supabase RLS policies, RPC privileges, migrations, and storage policies through static repository review only.
3. Official reply draft/review/approve/send state machine and actor separation.
4. Booking/payment duplicate guards and state transitions.
5. Voice recording privacy, private bucket access, signed URL handling, transcription boundary, and retention gaps.
6. Absence of general customer image/video/file upload paths.
7. Module pause enforcement on server/API paths, not UI visibility alone.
8. Arabic/English localization, RTL/LTR, bilingual exports, and mobile/iPhone behavior.
9. Dependencies, secret exposure, CI workflows, build/test integrity, and supply-chain risks.
10. Alignment between source code, migrations, acceptance criteria, and current readiness records.

The audit agent has **no direct Supabase credentials** in v1. It may inspect checked-in SQL and sanitized owner-provided reports. Live database or Security Advisor checks remain a separate, human-controlled operation.

## 6. Data protection and external model disclosure

The five model providers are external processors for submitted prompts/code. Before enabling a provider, the owner must review its current API terms, retention/training settings, region options, and data-processing commitments.

Send only the minimum files and code excerpts needed for each task. Exclude:
- all `.env*` files and secrets;
- API keys, tokens, cookies, private keys, and credentials;
- real customer, expert, employee, payment, identity, or voice data;
- production database dumps and unredacted logs;
- unrelated repository history or files.

Secret scanning and redaction must happen before model submission, not after it. If a scan detects a likely secret or personal data, stop the run and require owner review.

## 7. Human approval and prohibited actions

The audit identity is read-only. The workflow must not:
- edit source code or migrations;
- create commits or branches;
- open, approve, merge, or close pull requests;
- modify repository settings or Actions workflows;
- access GitHub secrets;
- deploy or alter hosting;
- connect to or mutate production Supabase;
- send customer messages, payments, legal notices, or public claims.

A future approval action must show the exact target repository, branch, commit, diff, files, tests, and requested permission before asking the owner. Approval is action-specific and expires after the action.

## 8. Availability and operational requirements

- Self-host the coordinator and gateway on a dedicated owner-controlled server; do not host the audit service inside the EGID0 customer-facing application.
- Separate the control plane, model gateway, and disposable test runner.
- Store workflow state and reports with encryption at rest and restricted access.
- Keep provider keys in a server-side secret manager; never in the browser or Git repository.
- Apply per-provider budget caps, request limits, timeouts, and circuit breakers.
- Log model/provider/version, prompt-template version, input commit SHA, tool calls, timestamps, usage/cost, and report hash. Redact prompt/code content from routine logs.
- Back up workflow metadata and approved reports; do not retain full source snapshots longer than operationally required.
- Monitor failed provider calls, runaway costs, queue depth, and repeated tool errors.

## 9. Definition of done for v1

V1 is ready only when:
- the service runs on the approved self-hosted infrastructure;
- all five API providers pass a connectivity test using server-side credentials;
- GitHub access is restricted to the EGID0 repository and read-only;
- a pinned commit can be audited without modifying the repository;
- tests run in a disposable isolated runner;
- findings include exact evidence and verified test results;
- conflicting model opinions are retained and adjudicated;
- the report is reproducible from commit SHA + configuration version;
- the workflow pauses before any write action;
- no secrets or real customer data are sent to model providers;
- owner reviews and signs off on the first full audit.

## 10. Source references

- LiteLLM provider catalogue: https://docs.litellm.ai/docs/providers/
- LiteLLM supported endpoints: https://docs.litellm.ai/docs/supported_endpoints
- LangGraph overview and human-in-the-loop: https://docs.langchain.com/oss/python/langgraph/overview
- OpenHands LLM integration reference (optional future worker): https://docs.openhands.dev/
- GitHub fine-grained permissions and GitHub App documentation: https://docs.github.com/en/apps/creating-github-apps
