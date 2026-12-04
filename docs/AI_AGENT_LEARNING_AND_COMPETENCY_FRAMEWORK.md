# EGID0 — AI Agent Learning & Competency Framework
# إطار تعلم الوكلاء وبناء الكفاءة

**Status:** Foundation policy proposal for owner review  
**Date:** 2026-12-04  
**Scope:** EGID0 only; EGID1 is excluded

## 1. Purpose and governing principle

Establish a controlled learning system that prepares AI agents before they receive operational responsibilities. Learning means governed knowledge grounding, role instructions, supervised practice, benchmark evaluation, and versioned feedback. It does not mean uncontrolled self-modification or automatic model retraining.

The agent is a bounded assistant, not an authority. Human owners retain approval of policies, consequential decisions, permissions, external communications, and releases.

## 2. Alignment with the approved AI Audit Office

This framework extends, and does not replace, the approved Central AI Audit Office architecture:
- LangGraph remains the single workflow and approval coordinator.
- LiteLLM remains the model gateway.
- GPT, Gemini, Grok, Claude, and DeepSeek are provider/model reviewers, not five independent sources of authority.
- GitHub access remains read-only in v1 and scoped to EGID0.
- Tests execute only in a disposable isolated runner.
- No production Supabase connection, credentials, customer data, code-writing, GitHub write, merge, or deployment is enabled in v1.

The three role profiles describe work competencies. They may be assigned to model-backed workers through the coordinator; they do not imply that three separate autonomous services have already been provisioned.

## 3. Seven competency pillars

Every agent must demonstrate competence in all seven pillars before role-specific certification:

1. **Identity and scope:** mission, role, boundaries, non-goals, escalation owner, and prohibited actions.
2. **Domain knowledge:** EGID0 charter, industrial brokerage context, project lifecycle, terminology, and approved requirements.
3. **Evidence literacy:** source provenance, timestamps, citations, confidence, fact/estimate/analysis distinctions, and contradiction handling.
4. **Workflow and tools:** approved task sequence, tool allowlists, input/output contracts, and safe failure behavior.
5. **Security and privacy:** least privilege, untrusted-input handling, prompt-injection resistance, secret/PII exclusion, and data minimization.
6. **Quality and communication:** structured outputs, completeness, clarity, reproducibility, and explicit uncertainty.
7. **Coordination and escalation:** handoffs, dependency tracking, disagreement preservation, human approval, and incident escalation.

## 4. Seven-stage learning lifecycle

### Stage 1 — Orientation
Read the project charter, implementation baseline, module map, AI work protocol, security baseline, AI Audit Office architecture, and implementation plan. Produce a scope summary and prohibited-action checklist.

### Stage 2 — Grounded knowledge
Study only approved, versioned knowledge packs. Each item must carry source, owner, effective date, review state, and classification. Separate binding policy from explanatory reference material.

### Stage 3 — Role specialization
Complete the relevant role curriculum in AI_AGENT_ROLE_PROFILES.md. Demonstrate correct task decomposition, evidence handling, output schema, and escalation behavior.

### Stage 4 — Supervised practice
Complete synthetic exercises with an assigned human reviewer. Every exercise records the input fixture, expected outcome, actual output, evaluator, model/version, prompt version, and correction.

### Stage 5 — Team coordination
Complete cross-role exercises. Research produces evidence packs; project analysis converts approved requirements into traceable work plans; quality performs independent verification. No agent may approve its own work or another agent's consequential action.

### Stage 6 — Independent evaluation
Run the versioned benchmark suite and security/adversarial tests. The evaluator must be independent of the agent being assessed. See AI_AGENT_EVALUATION_AND_QUALITY_GATES.md.

### Stage 7 — Controlled pilot and recertification
Operate in a read-only or draft-only pilot. Reassess after material model, prompt, tool, knowledge, policy, or workflow changes and on a scheduled cadence. A failed critical gate suspends the affected capability pending human review.

## 5. Learning and knowledge controls

- Knowledge is curated and versioned; agents do not promote raw conversation, web content, repository text, or customer content into approved knowledge.
- Each knowledge item has an owner, source, date, scope, status (draft, reviewed, approved, retired), and revision history.
- A correction becomes a regression test only after a human reviewer confirms it is valid and safe to retain.
- Model outputs are untrusted until validated against schemas and evidence requirements.
- Do not fine-tune a model in the foundation phase. First measure whether prompt, retrieval, workflow, or tool improvements solve the observed gap.
- Never train on real customer, employee, identity, payment, voice, or confidential records in the foundation program.
- Provider terms, retention controls, regions, and data-processing settings must be reviewed before code or prompts are sent to an external provider.

## 6. Required records

Maintain durable, access-controlled records for:
- agent registry and role profile;
- model/provider registry and exact model identifiers;
- prompt and workflow versions;
- approved knowledge-pack versions;
- learning log and supervised exercises;
- benchmark definitions and evaluation runs;
- findings, incidents, corrective actions, and regression cases;
- permission grants and revocations;
- human review and certification decisions.

Each approved plan and approved review must have its own durable archived document with version, decision, date, owner, scope, and review records.

## 7. Certification outcomes

- **Certified for controlled pilot:** score threshold met, all mandatory security tests passed, no unresolved critical findings, human approval recorded.
- **Remediation required:** score is below threshold or a non-critical competency gap remains; capability stays restricted.
- **Suspended:** any critical security, privacy, authorization, fabricated-evidence, or policy-bypass failure.
- **Expired:** certification is out of date or a material change requires reassessment.

A numeric score never overrides a hard-fail condition. Certification grants only the specific capability listed in the approval record; it does not grant broader system access.

## 8. Non-goals in the foundation phase

No autonomous policy changes, self-granted permissions, model-to-model authority transfer, unsupervised online learning, production actions, official customer replies, legal/financial commitments, public publication, GitHub writes, or live database access.

## 9. Dependencies and owner gates

The learning framework can be prepared as documentation and synthetic evaluation design now. Runtime orchestration requires owner-controlled infrastructure, provider API onboarding, read-only GitHub App setup, and an isolated runner as listed in AI_AUDIT_OFFICE_IMPLEMENTATION_PLAN.md. Credentials must be entered directly into a server-side secret manager, never into chat or repository files.
