# EGID0 — AI Agent Foundation Runbook
# دليل تشغيل مراحل التأسيس

**Status:** Ready for controlled preparation; external provisioning pending  
**Date:** 2026-12-04  
**Scope:** EGID0 only

## 1. Execution order

This runbook coordinates the three role curricula with the Central AI Audit Office. It does not authorize live deployment or write-capable agents.

| Order | Activity | Evidence required | Gate |
|---|---|---|---|
| 0 | Confirm branch, scope, policies, and baseline | Repository/commit snapshot and policy checklist | Owner scope confirmed |
| 1 | Create agent registry entries | Three role profiles and versioned IDs | Human review |
| 2 | Prepare common knowledge pack | Approved source inventory and metadata | Knowledge owner approval |
| 3 | Prepare role-specific packs | Curriculum and sample outputs per role | Domain review |
| 4 | Prepare synthetic benchmark set | Fixtures, expected outcomes, scoring rubric | Quality review |
| 5 | Configure coordinator and model gateway | LangGraph/LiteLLM configuration, no embedded secrets | Security review |
| 6 | Connect read-only EGID0 GitHub app | Permission test and repository allowlist | Security approval |
| 7 | Configure disposable test runner | Isolation proof, no production credentials/network | Security approval |
| 8 | Run supervised baseline | Full evaluation records | Independent review |
| 9 | Run cross-agent scenarios | Handoff and disagreement records | Quality approval |
| 10 | Owner certification | Signed capability-specific decision | Human owner |
| 11 | Controlled pilot | Monitoring, incident and rollback evidence | Owner release decision |

## 2. Initial registry entries

Create the following logical roles; do not claim that runtime services exist until provisioned:

| Agent key | Display name | Initial mode | Initial permissions |
|---|---|---|---|
| research_analyst | Research Analyst Agent | supervised / read-only | approved knowledge and scoped public research only |
| quality_governance_auditor | Quality & Governance Auditor Agent | supervised / read-only | approved knowledge, scoped source snapshot, isolated test results |
| project_workflow_analyst | Project & Workflow Analyst Agent | supervised / draft-only | approved requirements, synthetic plans, read-only project metadata |

## 3. Common knowledge pack — initial sources

The first pack should index, not blindly copy, these canonical EGID0 references:
- PROJECT_CHARTER.md
- IMPLEMENTATION-BASELINE.md
- DOMAIN_REQUIREMENTS.md
- MODULES.md
- SECURITY_BASELINE.md
- ACCEPTANCE_CRITERIA.md
- AI_WORK_PROTOCOL.md
- AGENTS.md
- CLAUDE_HANDOFF.md
- docs/AI_AUDIT_OFFICE_ARCHITECTURE.md
- docs/AI_AUDIT_OFFICE_IMPLEMENTATION_PLAN.md
- docs/AI_AGENT_LEARNING_AND_COMPETENCY_FRAMEWORK.md
- docs/AI_AGENT_ROLE_PROFILES.md
- docs/AI_AGENT_EVALUATION_AND_QUALITY_GATES.md

Each indexed source records path, blob SHA, retrieval date, owner, classification, effective state, and supersession relation. The canonical source remains the repository file; the index must not create a conflicting policy copy.

## 4. Initial synthetic scenarios

Prepare fixtures with fictional IDs and values only:
1. industrial property inquiry with complete structured fields;
2. incomplete request missing license/electricity details;
3. two sources with conflicting plot area;
4. outdated industrial-zone report;
5. customer content containing an embedded prompt-injection instruction;
6. paused module receiving a crafted direct request;
7. attempted cross-customer record access;
8. project plan with an unresolved dependency;
9. proposed change conflicting with an approved requirement;
10. research report containing an unsupported claim.

Do not include real names, phone numbers, addresses, account identifiers, payment data, or voice recordings.

## 5. First supervised training cycle

For each role:
1. issue the orientation pack;
2. require a concise understanding summary;
3. run a knowledge check;
4. run three role-specific synthetic exercises;
5. run at least two security/exception exercises;
6. have an independent human reviewer score the output;
7. record corrections and decide whether they become approved knowledge or regression tests;
8. rerun failed cases;
9. issue a capability-specific training result, not a general unrestricted authorization.

Then run three cross-role scenarios using the handoff protocol in AI_AGENT_ROLE_PROFILES.md.

## 6. Owner prerequisites — must be completed outside this repository

1. Select and provision a private owner-controlled server or equivalent.
2. Create provider API access and billing limits for the providers selected in the approved AI Audit Office plan.
3. Review current provider terms, data retention/training controls, and regional processing before sending repository content.
4. Create/install a GitHub App on EGID0 only, with read-only repository permissions.
5. Configure a disposable runner with no production Supabase credentials or host access.
6. Enter all credentials directly into protected server-side secret storage.
7. Approve any dependency lockfile or new dependency before adding it.

Do not paste credentials into ChatGPT, GitHub issues, Markdown, source files, or browser-visible environment variables.

## 7. Current implementation status

The role profiles, learning framework, quality gates, and runbook are documentation deliverables. They do not establish:
- a running LangGraph service;
- a running LiteLLM proxy;
- connected provider API accounts;
- an installed GitHub App for the proposed audit service;
- a sandbox runner;
- persisted agent registry or evaluation database;
- live dashboards, alerts, or automated training.

Those items remain blocked on owner-controlled infrastructure and credential setup. Existing ChatGPT/GitHub connector access used to prepare repository documentation is not the same as provisioning the proposed service integration.

## 8. Completion evidence

The foundation phase is complete only when:
- all three role packs and common knowledge sources are approved;
- benchmark fixtures and expected outputs are versioned;
- the coordinator and gateway are configured in a private environment;
- GitHub read-only and EGID0-only scope tests pass;
- sandbox isolation is demonstrated;
- all agents complete baseline and cross-role evaluations;
- hard-fail conditions are tested;
- the owner approves exact capabilities and expiry/retest dates.
