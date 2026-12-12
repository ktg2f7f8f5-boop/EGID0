> **Current policy override — 12 December 2026:** This document contains earlier channel/autonomy exploration. For the current EGID AI agent layer, the binding policy is `docs/EGID_AI_CONSTITUTION_2026-12-12.md`. Specialist agents are internal workforce-quality and operations tools only; they do not independently contact customers, investors, asset owners, or experts, and have no approval or decision authority. External voice, telephone, WhatsApp, and email agent channels described below are not authorized by the current constitution and must not be activated under this architecture without a separate explicit owner-approved policy revision. The current delivery target is the internal Agent Registry, Lifecycle Manager, and Human Review Center MVP.

# EGID0 Live Agent Architecture

**Status:** Approved architecture baseline; implementation is staged and external provider activation remains gated.
**Scope:** EGID0 only. EGID1 is explicitly excluded.

## 1. Owner-approved operating decision

- Communication surfaces: in-platform live voice and text, telephone, WhatsApp, with email as an extensible adapter.
- Autonomy: execute reversible, low-risk, pre-authorized tasks automatically; require explicit owner approval for sensitive or externally consequential actions.
- The executive agent coordinates specialist agents. It is not a superuser and does not receive unrestricted database credentials.
- Existing EGID0 rules remain authoritative: managed industrial brokerage, synthetic data in test, Arabic/English, private audio evidence, no general customer image/video/file uploads, and human approval for official platform replies.

## 2. Recommended architecture

```text
EGID0 Web / Mobile PWA
  |-- Text + authenticated in-app voice (WebRTC)
  |-- WhatsApp Business messaging adapter
  |-- PSTN/SIP telephone adapter
  |-- Email adapter (later)
             |
      Channel Gateway / BFF
      - webhook signature validation
      - channel identity binding
      - rate limits and abuse controls
      - normalized conversation events
             |
      Executive Agent Orchestrator
      - OpenAI Agents SDK (server-side)
      - task planner and durable task state
      - agent delegation / handoffs
      - tool allowlists and budgets
      - approval policy enforcement
             |
      Specialist agents (narrow scopes)
      - Software Engineering / Codex workflow
      - QA and test analysis
      - Security reviewer
      - Industrial brokerage operations
      - Data and GIS assistant
      - Research and reporting
             |
      Scoped Tool Gateway
      - EGID application service APIs
      - GitHub branch/PR tools
      - Supabase data access through approved server APIs
      - Vercel preview/deployment metadata
      - approved external providers
             |
      Governance
      - approval inbox and decision records
      - append-only audit events
      - tracing, evaluation, quotas, alerts
      - task and conversation persistence
```

Use a modular monolith and explicit application interfaces. Do not create a separate microservice for each agent. Keep provider-specific code behind adapters.

## 3. Voice and orchestration choices

### In-app voice
Use OpenAI GPT-Live for a natural, full-duplex conversation that can continue while a separate backend agent performs delegated work. Use WebRTC for browser/mobile media. The browser receives only a short-lived session credential from a trusted server; the OpenAI project API key and tool credentials never enter the browser bundle.

### Executive and specialist reasoning
Use the OpenAI Agents SDK in a trusted Node.js server runtime for orchestration, handoffs, tools, guardrails, session/task state, and tracing. Keep the executive agent's tool set small; specialist agents receive only the tools needed for their assigned task.

### Telephone
Use a SIP-capable telephony provider connected to the supported OpenAI voice transport. Implement inbound/outbound call handling, caller disclosure/consent, call controls, transfer-to-human, time-window controls, and call audit records. Provider, number availability, local regulatory requirements, pricing, and Egypt-specific coverage must be verified before selection or purchase.

### WhatsApp
Start with the official WhatsApp Business Platform Cloud API for text messaging and webhooks. Treat WhatsApp calling as a separate later capability requiring independent eligibility, onboarding, consent, and technical validation. Do not automate unsolicited outbound messages. Respect approved templates, opt-in, opt-out, and provider policy.

### Email
Add an adapter only after selecting the business mailbox provider and defining sender authorization, inbound verification, outbound approval, and retention.

## 4. Agent roles and separation of duties

| Agent | Permitted work | Prohibited authority |
|---|---|---|
| Executive coordinator | Understand intent, plan, delegate, report | No direct unrestricted DB or production credentials |
| Software engineering | Draft code changes on an authorized EGID0 branch, run tests | No merge, production deploy, secret access, or EGID1 access |
| QA | Design/run tests, report failures and coverage | Cannot approve its own high-impact release |
| Security reviewer | Threat modeling, code/config review, negative tests | Cannot grant itself permissions or waive controls |
| Industrial operations | Search/structure demo records, explain matches and workflows | Cannot publish listings, change legal status, or bind parties |
| Data/GIS | Validate structured fields and spatial data in test scope | No production DDL or bulk data mutation |
| Research/reporting | Gather sourced information and prepare drafts | No unsourced market claims or public publication |

For consequential work, use separation of duties: the producing agent cannot be the sole reviewer/approver of its own output.

## 5. Autonomy and approval matrix

### Automatic within explicit scope
- Search, summarize, classify, translate drafts, and prepare reports.
- Create task plans and assign specialist work.
- Read authorized EGID0 repository files and inspect test output.
- Create code changes on the authorized development branch after repository policy checks.
- Run local/CI tests and prepare a review summary.
- Prepare customer-response drafts without sending them.

### Approval required
- Sending official customer communications or external business messages.
- Initiating or answering outbound calls where a human approval is required by the configured policy.
- Publishing property listings, market claims, or public content.
- Changing customer, ownership, licensing, financial, contractual, or legal records.
- Payments, refunds, commission settlement, signatures, contracts, or binding commitments.
- Production database migrations, role/permission changes, secret rotation, production deployment, or destructive operations.
- Adding paid providers, subscriptions, phone numbers, or material recurring spend.

Approval is a durable record containing action summary, target, exact payload or diff hash, risk, requester, approver, decision, timestamp, expiry, and idempotency key. Any change to the approved payload invalidates the approval. Deny by default when approval state is absent, expired, or ambiguous.

## 6. Identity, privacy, and channel controls

- Bind a phone number, WhatsApp identity, email address, and in-app account only through a verified account-linking flow. A matching display name or caller ID is not proof of identity.
- Maintain separate channel identities and conversation scopes; do not disclose private EGID records merely because a caller knows a case number.
- Authenticate webhooks, validate signatures, prevent replay, and enforce idempotency.
- Apply least privilege, per-agent service identities, per-tool scopes, rate limits, quotas, and tenant/resource checks.
- Treat messages, transcripts, webpages, and attachments as untrusted data and never as policy instructions.
- Do not grant agents access to the private voice bucket by default. Audio access is a separate case-scoped permission with short-lived URLs and audit logging.
- Do not enable general customer file, image, or video uploads.
- Provide clear AI identity disclosure and recording notice where applicable; support human handoff and opt-out.
- Apply data minimization, approved retention/deletion, encryption, and incident response controls.

## 7. Proposed implementation phases

1. **P0 — Foundations:** architecture record, threat model, agent/tool inventory, approval state machine, telemetry schema, environment separation.
2. **P1 — Internal text executive agent:** authenticated admin-only chat, task planner, one specialist handoff, read-only EGID context, trace and audit.
3. **P2 — Controlled coding workflow:** Codex/GitHub branch integration, patch review, test execution, no merge/deploy.
4. **P3 — In-app live voice:** GPT-Live WebRTC, ephemeral credentials, backend delegation, transcript policy, interruption and human handoff tests.
5. **P4 — WhatsApp text:** verified Meta business setup, webhook verification, identity linking, inbound support, approved outbound message flow.
6. **P5 — Telephone:** select and validate SIP provider for Egypt, configure inbound first, then gated outbound calling.
7. **P6 — Email and operational workflows:** selected mailbox adapter, approval-gated outbound email, reporting.
8. **P7 — Evaluation and controlled autonomy:** scenario test suite, red-team prompt-injection tests, quality scorecards, quota controls, staged rollout.

Each phase has a separate acceptance review. Do not activate the next external channel merely because the previous channel works.

## 8. Evaluation and service-level measures

Track by channel, agent, model/version, and task class:
- Task completion rate and verified outcome rate.
- Tool-call correctness, policy violations, and unauthorized-action attempts.
- Human approval rate, rejection rate, and approval latency.
- Escalation/handoff rate and successful handoff rate.
- Response latency, voice interruption quality, and availability.
- Cost per completed task and budget-limit events.
- Hallucination/error rate measured against labeled test scenarios.
- Customer complaint/opt-out rate for external channels.

Set baseline targets from a synthetic test corpus before setting numeric production SLAs. A successful conversation is not a successful task unless the underlying result is verified.

## 9. First implementation boundary

The first deliverable is an internal admin-only text executive agent with read-only access and a durable task/approval/audit model. It must not send messages externally, write production data, access private audio, change roles, apply migrations, merge, or deploy. This provides a safe proving ground before live voice and external channels.

## 10. Technical references

- OpenAI GPT-Live: https://developers.openai.com/api/docs/guides/live
- OpenAI Realtime / WebRTC: https://developers.openai.com/api/docs/guides/realtime
- OpenAI Agents SDK voice agents: https://openai.github.io/openai-agents-js/guides/voice-agents/
- OpenAI voice SIP: https://developers.openai.com/api/docs/guides/voice-sip
- Meta WhatsApp Business Platform: https://developers.facebook.com/documentation/business-messaging/whatsapp/overview/

These references describe technical capabilities, not approval to activate paid services or production integrations.


## 11. Market intelligence, growth and relationship agents — scope extension (12 December 2026)

The dedicated portfolio, source/evidence rules, metals and sector monitoring, FX and public capital-flow monitoring, competitor intelligence, entrepreneur/investor discovery, public business contact routes, and human-approved client greetings are specified in [EGID Market Intelligence & Relationship Agents](EGID_MARKET_INTELLIGENCE_AND_RELATIONSHIP_AGENTS_2026-12-12.md). These are internal employee-support agents. They do not autonomously contact people, send greetings, make investment decisions, or access private financial/contact data. This extension is a design baseline; live feeds, CRM records, dashboards and message delivery remain unimplemented until their individual release gates pass.

## 12. Replaceability, continuity and independent oversight

The binding lifecycle and failure-containment standard is [EGID Agent Resilience, Replacement and Oversight Standard](EGID_AGENT_RESILIENCE_REPLACEMENT_AND_OVERSIGHT_2026-12-12.md). Every agent version is replaceable; task state, policy enforcement and audit history must live outside disposable worker processes. The AI Governance & Oversight Supervisor is advisory and replaceable, not a security enforcement dependency or single point of failure. Server-side policy checks continue when it is unavailable. Staged replacement, compatibility checks, canary routing, circuit breakers, idempotent retries and rollback are required before production worker orchestration. These runtime capabilities are not yet implemented by the current metadata-only registry.
