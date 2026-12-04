# EGID0 — Role, Platform and Agent Separation

**Status:** architecture baseline for implementation  
**Scope:** EGID0 only. EGID1 is explicitly excluded.  
**Security principle:** identity is centralized; authorization is enforced server-side and at the database boundary; each platform exposes only the capabilities required by its user class.

## 1. Three separate architecture dimensions

Do not model roles, platforms, and agents as interchangeable concepts.

- **Role** answers: who is this identity, and what business actions may it perform?
- **Platform / portal** answers: which interface and workflows are available to this identity?
- **Agent / service identity** answers: which bounded machine process may read, analyze, or execute a narrowly defined task?

A user can have more than one role, but each role must be explicitly granted and scoped. A platform is not itself a permission. An AI agent is never implicitly an administrator.

## 2. Platform / portal separation

| Platform surface | Intended users | Allowed scope | Explicit exclusions |
|---|---|---|---|
| Public website | Visitors and prospects | Public company information, verified published industrial opportunities, service overview, request entry point | No private client records, internal notes, owner data, admin controls |
| Client portal | Verified clients/investors | Own profile, own requests, approved messages, own project milestones, assigned documents | No other clients' records, internal broker notes, provider-only data |
| Broker / operations workspace | Authorized EGID brokers and operations staff | Assigned leads, property qualification, client requirements, negotiations, controlled case updates | No owner security settings, no unrestricted financial or user administration |
| Property / asset verification workspace | Designated verifiers and legal reviewers | Assigned asset evidence, verification checklist, site/legal review outcomes | Cannot self-approve a record where separation of duties is required |
| Expert / provider portal | Approved external experts and providers | Own profile, assigned service requests, scoped deliverables and status | No client-wide CRM, no unrelated projects, no internal EGID notes |
| Project delivery workspace | Assigned project team and client participants | Project-specific phases, dependencies, deliverables, responsibilities | No unrelated projects or cross-client visibility |
| Admin control plane | Explicitly authorized owner/admin personnel | User/role administration, policy configuration, queues, audit, controlled publication | No bypass of RLS; high-risk changes require step-up authentication and audit |
| AI audit / orchestration control plane | Owner-approved operators and isolated agents | Synthetic or explicitly approved, redacted evidence; read-only repository analysis by default | No customer-facing replies, production DB credentials, autonomous merges/deploys |
| Internal finance / oversight | Explicit finance and oversight roles | Scoped payment verification, commission and reconciliation data, audit reports | No unrelated legal, HR, or security administration |

Portal separation is both UI and backend separation. Hiding a button is not authorization.

## 3. Human role catalogue

Use stable role identifiers, not display names, as authorization inputs.

| Role ID | Purpose | Core permissions |
|---|---|---|
| `platform_owner` | Accountable owner | Approve critical policy changes, assign top-level roles, approve releases and high-risk actions |
| `security_admin` | Security operations | Review access, sessions, audit alerts, security controls; cannot silently alter financial records |
| `platform_admin` | Platform administration | Manage approved catalogs, workflow configuration, queues and user support |
| `broker_manager` | Brokerage supervision | Assign brokers, review cases, approve defined deal-stage transitions |
| `broker` | Brokerage execution | Access assigned leads/assets, qualify requirements, record negotiations and submit offers |
| `asset_verifier` | Property verification | Review assigned property evidence and record verification outcomes |
| `legal_reviewer` | Legal review | Review assigned legal documents and issue scoped review outcomes |
| `finance_reviewer` | Financial verification | Verify assigned payment evidence and reconciliation entries |
| `project_manager` | Project coordination | Manage assigned project phases, dependencies, deliverables and task ownership |
| `expert_provider` | External service provider | Access own profile and explicitly assigned service/project scope |
| `client` | Investor / client | Access own profile, requests, messages and authorized project data |
| `auditor_readonly` | Independent review | Read permitted records and audit evidence; no mutation |
| `support_agent` | Client support | Limited support tickets and approved communication; no unrestricted commercial data |

Role assignment must include scope (organization, project, case, asset, or assigned record), grantor, reason, creation time, expiry/review date, and revocation status. Avoid a single global `is_admin` boolean as the authorization model.

## 4. Separation of duties and approval gates

- A person who submits an asset for verification must not be the sole final approver of that same asset.
- A broker may submit a deal for review; a designated manager approves the configured milestone.
- A payment submitter cannot verify their own payment evidence.
- An expert may submit deliverables; the assigned client/EGID reviewer accepts or requests correction.
- An official response is drafted by an authorized staff member and published only after the configured approval step.
- Owner/security changes require step-up authentication, reason capture, and immutable audit evidence.
- Emergency access must be time-bound, justified, alerted, and reviewed after use.

## 5. Agent and machine identity boundaries

Agents are service identities with explicit scopes, not human roles.

| Agent | Purpose | Default access | Prohibited actions |
|---|---|---|---|
| `requirements_analyst` | Normalize industrial requirements | Synthetic or explicitly approved redacted case data | Contact clients, publish offers, change records |
| `property_matcher` | Rank candidate assets against criteria | Approved structured property and requirement fields | Mark verification complete, negotiate, publish |
| `market_researcher` | Prepare market intelligence briefs | Approved public sources and aggregated internal metrics | Export personal data, contact prospects |
| `document_checker` | Flag missing/expired documents | Explicitly assigned redacted document metadata | Give final legal approval, alter source files |
| `workflow_coordinator` | Route tasks and enforce deterministic states | Workflow metadata and task contracts | Grant itself permissions, approve its own output |
| `code_reviewer` | Inspect repository changes | Read-only repository checkout | Commit, merge, deploy, access production secrets |
| `test_runner` | Execute tests in isolated environment | Synthetic fixtures and disposable test credentials | Production DB access, customer data access |
| `security_reviewer` | Analyze policy/configuration risks | Read-only code and approved security evidence | Change policies or disable safeguards |

Every agent invocation records: agent ID/version, model/provider, task ID, input classification, source references, tool allowlist, output, confidence/limitations, reviewer, and final disposition. Do not place raw customer PII, identity documents, payment details, or private voice recordings into consumer/free model APIs.

## 6. Authentication and authorization architecture

- One identity provider / Supabase Auth tenant may serve the portals, but each portal must use route guards plus server/database authorization.
- Prefer separate portal route groups and distinct navigation shells. Share design tokens and low-risk UI primitives, not privileged data hooks.
- Keep role grants and scoped memberships in protected tables; clients cannot write their own role grants.
- Use Postgres RLS for every tenant/client-scoped table. Deny by default and test both allowed and forbidden paths.
- Use server-side functions for privileged operations. Never ship service-role keys or provider secrets to browser code.
- Enforce Storage bucket policies, object path ownership, short-lived signed URLs, file type/size limits, and audit of access.
- Use MFA/step-up for owner, security, finance approval, role changes, export, and publication actions where supported.
- Session revocation and role removal must take effect promptly; do not rely on stale client-side claims alone.
- Log authorization failures and high-risk actions without logging tokens, passwords, full document contents, or raw private messages.

## 7. Suggested permission model

Use capability strings with scope checks. Examples:

- `property.read.published`
- `property.read.assigned`
- `property.create`
- `property.submit_verification`
- `property.verify.basic`
- `property.verify.legal`
- `property.publish.approve`
- `brokerage.case.read.assigned`
- `brokerage.case.assign`
- `brokerage.offer.submit`
- `brokerage.deal_stage.approve`
- `project.read.assigned`
- `project.phase.update.assigned`
- `finance.payment.verify.assigned`
- `official_reply.draft`
- `official_reply.publish.approve`
- `user.role.grant`
- `security.audit.read`
- `release.approve`

Authorization decision = authenticated identity + active role grant + requested capability + matching record scope + policy conditions. If any element is missing, deny.

## 8. Data separation and classification

| Classification | Examples | Handling |
|---|---|---|
| Public | Approved public pages and published property summary | Public read only |
| Internal | Catalog drafts, operating procedures, aggregate reports | Staff access by role |
| Confidential | Client requirements, negotiations, provider contracts | Assigned case/project scope |
| Restricted | Identity documents, bank evidence, private voice, credentials, security logs | Narrow purpose, explicit reviewer, encrypted storage, audited access, short retention |
| Synthetic | Test users, fabricated assets, generated cases | Preferred for CI, agent evaluation and demos |

Do not duplicate the same sensitive record into separate portal databases merely to achieve UI separation. Keep a canonical record with scoped access, and create separate read models only where justified and privacy-reviewed.

## 9. Implementation sequence

1. Inventory existing Supabase tables, RLS policies, grants, storage buckets, routes, and existing role fields. No schema assumptions.
2. Produce a permission matrix mapping every existing screen/action/query to role, capability, scope, and policy.
3. Add automated authorization tests with at least: client A, client B, broker, manager, provider, verifier, finance reviewer, owner, and unauthenticated identity.
4. Split route groups and navigation shells without moving data ownership.
5. Introduce explicit capability checks in server-side use cases and repositories.
6. Add scoped agent identities and mock-only orchestration contracts.
7. Harden audit, MFA/step-up, file access, revocation, and export controls.
8. Run security tests and owner review before enabling any real user role grants.

## 10. Acceptance criteria

- No portal can access another portal's restricted data merely by changing a URL or calling an API directly.
- Client A cannot read Client B's records, including Storage objects.
- External providers see only assigned requests and approved project deliverables.
- Brokers cannot approve their own high-risk verification or finance actions.
- Agents cannot gain human roles, escalate scopes, or invoke tools outside their allowlist.
- No agent can publish, message customers, merge, deploy, or mutate production data by default.
- Owner/admin actions are auditable and protected by step-up controls.
- RLS and Storage policies have positive and negative tests in CI.
- Public content contains only records that passed the explicit publication gate.

## 11. Explicit non-goals

This document does not create or grant roles, change live RLS, create portals, migrate users, or modify database schemas. Those changes require an inventory of the current implementation, tests, and a separately reviewed migration plan.
