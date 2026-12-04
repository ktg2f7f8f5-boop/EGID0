# EGID0 — Central AI Audit Office Implementation Plan
# خطة تنفيذ وربط وكيل التدقيق المركزي

Status: **Approved plan — no infrastructure or provider credentials provisioned yet**
Date: 2026-12-04
Repository: `ktg2f7f8f5-boop/EGID0`
Working branch: `audit/initial-baseline`
Protected boundary: EGID0 only; never access or modify EGID1.

## Executive decision

Build the first release as a self-hosted audit control plane:
- LangGraph: workflow and approval state machine.
- LiteLLM Proxy: unified gateway for GPT, Gemini, Grok, Claude, and DeepSeek APIs.
- GitHub App: read-only source and pull-request access to EGID0.
- Disposable sandbox: deterministic test execution against a pinned commit.
- Report store/dashboard: evidence-backed findings and owner review.

OpenHands remains an optional later worker, not a required v1 component. No code-writing agent is enabled in the approved v1.

## Phase 0 — Baseline and governance (started)

Completed in this preparation:
- Confirmed the repository is `ktg2f7f8f5-boop/EGID0`, default branch `main`.
- Confirmed the existing authorized work branch is `audit/initial-baseline`.
- Read repository agent instructions, AI work protocol, project charter, security baseline, architecture, engineering baseline, current readiness, and CI workflow.
- Recorded that existing repository instructions prohibit main-branch changes, EGID1 access, live Supabase mutations, production deployment, and unapproved dependencies.
- Confirmed the existing CI runs `npm test` and `npm run build`; current CI does not yet run the multi-model audit service.
- Confirmed the repository currently has no `package-lock.json`; reproducible sandbox setup is a prerequisite.

No provider credentials, server, GitHub App, or external service has been configured by this preparation.

## Phase 1 — Infrastructure decision and secure hosting

Deliverables:
1. Dedicated owner-controlled VPS or equivalent self-hosted compute, separate from the EGID0 application.
2. Domain/subdomain and TLS termination for the private audit dashboard/API.
3. Container runtime and isolated network segments for:
   - LangGraph coordinator;
   - LiteLLM gateway;
   - persistent workflow database;
   - disposable test runner;
   - private report storage.
4. Server-side secret manager or protected environment injection.
5. Monitoring, backups, resource limits, and a documented recovery procedure.

Security gates:
- No public unauthenticated dashboard.
- MFA for owner/admin access.
- No provider key in frontend/browser variables.
- No privileged container or Docker socket exposed to the agent.
- No production EGID0 database connectivity.

Owner action required before this phase: choose/provision the self-hosted server and private access method. This must not be performed by modifying EGID0 hosting.

## Phase 2 — Provider API onboarding

Create API access separately with each provider:
- OpenAI API for GPT.
- Google AI API for Gemini.
- xAI API for Grok.
- Anthropic API for Claude.
- DeepSeek API for DeepSeek.

For each provider:
1. Confirm API account, billing, current terms, data retention/training controls, and available regions.
2. Create a dedicated key for the audit service with least privilege.
3. Store the key only in the server secret manager.
4. Configure a LiteLLM model alias without hardcoding the key in YAML or source control.
5. Run a harmless connectivity/structured-output test.
6. Record provider, exact model ID, version/date if available, context limits, latency, and cost.
7. Set request and monthly budget caps.

Important: consumer subscriptions (ChatGPT, Gemini, Claude, Grok) are not assumed to provide API access. API billing and credentials are separate unless the provider explicitly documents a supported subscription-based API route.

Owner action required: create the five API credentials in the provider dashboards and enter them directly into the secured server configuration interface. Do not send the credentials in ChatGPT messages or GitHub.

## Phase 3 — GitHub read-only connection

Create a GitHub App dedicated to EGID0 and install it only on `ktg2f7f8f5-boop/EGID0`.

Initial permissions:
- Repository metadata: read.
- Contents: read.
- Pull requests: read.
- Checks: read, if needed.
- Actions workflow/run metadata and logs: read, if needed.

Do not request write permissions, administration, secrets, deployment, or workflow modification.

Integration tests:
- Read repository metadata and default branch.
- Resolve a requested branch and immutable commit SHA.
- Fetch a file and a pull-request diff.
- Read CI status and permitted logs.
- Verify requests to any other repository are rejected.
- Verify that create/update/merge/deploy operations are unavailable.

Do not install the app on EGID1 or grant organization-wide access.

## Phase 4 — LangGraph audit workflow

Implement typed workflow state and nodes:
1. intake and scope validation;
2. pinned GitHub snapshot;
3. file classification and exclusion;
4. secret/PII screening and redaction;
5. deterministic test plan generation;
6. isolated test execution;
7. parallel independent model reviews;
8. strict finding normalization;
9. deduplication and disagreement map;
10. evidence adjudication;
11. report generation;
12. human approval checkpoint.

Required workflow invariants:
- Every run binds to repository + branch + commit SHA.
- No tool call can change GitHub state in v1.
- Each model output is untrusted until validated.
- Findings without path/line/evidence cannot be marked verified.
- Tests must record command, exit code, stdout/stderr summary, and runner image digest.
- Model disagreement is preserved in the report.
- The graph pauses before any future write-capable operation.

## Phase 5 — Isolated test runner and CI alignment

Before running project code:
1. Approve and generate a dependency lockfile in a controlled branch.
2. Build a trusted dependency cache or use a narrowly allowlisted bootstrap network.
3. Run source tests in disposable containers with no production credentials.
4. Disable outbound network during test execution.
5. Capture and redact outputs.
6. Destroy the workspace after each run.

Initial EGID0 checks:
- `npm test`
- `npm run build`
- TypeScript and Vite build checks already included in `npm run build`
- secret scanning
- dependency vulnerability review
- SQL/RLS static review
- targeted authorization and workflow regression checks

Do not claim the agent executed any command until the runner actually returns its command and exit status. Do not treat a passing frontend build as proof of live Supabase security.

## Phase 6 — Reporting and owner review

Report formats:
- Markdown executive report for human review.
- JSON findings file for traceability and future dashboards.
- Optional SARIF export for compatible code-scanning interfaces, after schema validation.

Each report includes:
- repository, branch, commit SHA, and run ID;
- provider/model/version and prompt-template version;
- scope and excluded files;
- severity, confidence, path, line range, proof, impact, recommendation;
- deterministic test results and exact exit codes;
- model disagreements and adjudication rationale;
- unresolved risks and owner decisions;
- report hash and generation timestamp.

V1 reports are stored in the private audit system. Do not post comments, create branches, or open PRs automatically. A later GitHub write integration must be a separate owner-approved change.

## Phase 7 — Acceptance and controlled rollout

Run a non-production pilot on a pinned EGID0 commit and synthetic fixtures.

Acceptance checklist:
- [ ] Five providers respond through LiteLLM using server-side credentials.
- [ ] Provider budgets and timeouts are enforced.
- [ ] GitHub app can read EGID0 and cannot write.
- [ ] EGID1 is inaccessible to the integration.
- [ ] The runner cannot reach production Supabase or host secrets.
- [ ] Tests run only in disposable environments.
- [ ] Prompt injection in repository content cannot expand tool permissions.
- [ ] Reports are reproducible and evidence-linked.
- [ ] Disputed findings are retained rather than hidden by majority vote.
- [ ] The workflow pauses for owner approval before any write action.
- [ ] Owner signs off on the first full audit report.

## Immediate next actions

### Can be prepared now without credentials
- Maintain the architecture and implementation plan in this branch.
- Define the finding JSON schema and report template.
- Define the GitHub App permission manifest.
- Define provider alias/config templates with empty secret references.
- Define a threat model and v1 acceptance tests.

### Requires owner setup in external dashboards
- Provision the self-hosted server and private access.
- Create the five provider API accounts/keys and set billing limits.
- Create/install the read-only GitHub App on EGID0 only.

### Must remain blocked
- Any write access to GitHub.
- Any code modification by the agent.
- Any Supabase connection or live data operation.
- Any deployment, merge, or production release.
- Any EGID1 access.

## Operational note for iPhone-only project administration

The owner can perform provider and GitHub App setup through their web dashboards on iPhone. Credentials should be entered directly into the secured server's secret configuration UI, never pasted into chat. When a credential or external dashboard action is required, provide one precise step and wait for confirmation rather than asking the owner to handle several unrelated setup tasks at once.

## Phase 4A — Agent learning, role readiness, and quality governance

This phase is governed by the following companion documents:
- AI_AGENT_LEARNING_AND_COMPETENCY_FRAMEWORK.md
- AI_AGENT_ROLE_PROFILES.md
- AI_AGENT_EVALUATION_AND_QUALITY_GATES.md
- AI_AGENT_FOUNDATION_RUNBOOK.md

The three initial competency roles are Research Analyst, Quality & Governance Auditor, and Project & Workflow Analyst. These are role profiles within the Central AI Audit Office; they are not evidence that three runtime services have already been provisioned.

Before any controlled pilot:
1. approve the common knowledge pack and each role-specific curriculum;
2. version synthetic benchmark fixtures and expected results;
3. evaluate each role independently and in cross-role handoffs;
4. require zero hard-fail events and pass all mandatory security tests;
5. record a human, capability-specific certification decision;
6. keep all v1 agents read-only or draft-only, with no production Supabase access, GitHub writes, code edits, merge, or deployment.

This phase adds no provider, database, or repository credentials and does not authorize new dependencies. Infrastructure, provider API access, GitHub App installation, and isolated runner setup remain owner-controlled prerequisites.
