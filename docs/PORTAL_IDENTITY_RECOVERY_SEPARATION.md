# EGID0 / EGID / EGID3 — Portal and Trust Architecture

**Status:** Approved target architecture; implementation and isolation are staged, not yet production-verified.
**Scope of this repository:** EGID0 — senior administration only.

## 1. The three platforms

| Platform | Exclusive responsibility | Primary users |
|---|---|---|
| **EGID** | Customer portal: public discovery, customer accounts, inquiries, service requests, bookings, brokerage cases, project requests, and customer-owned tracking | Visitors and customers |
| **EGID3** | Professional portal: professional onboarding, credentials and profile review, assignments, case work, deliverables, schedules, and professional communications | Contractors, engineers, experts, consultants, department managers, and project managers |
| **EGID0** | Senior-management portal: governance, organization-wide oversight, policy, approvals, risk, audit, financial/operational indicators, access governance, and executive decisions | Platform owner and explicitly authorized senior administrators |

No platform is a renamed section of another. Each has its own application entry point, navigation, user journeys, and authorization boundary. EGID0 is not the customer portal and is not the professional work portal.

## 2. Unified connection without blended access

The three platforms are connected through a controlled integration layer:

- A central identity and federation design provides consistent identity linking where approved.
- Each application receives audience-restricted, short-lived credentials for its own APIs.
- EGID customer identities, EGID3 professional identities, and EGID0 privileged identities remain distinct security classes.
- Cross-platform actions pass through server-side APIs with explicit purpose, scope, and authorization checks.
- Shared identifiers and event contracts support coordinated workflows without granting broad database access.
- Every cross-platform request is attributable, logged, and auditable.

A unified connection does **not** mean a shared unrestricted session, shared browser storage, common passwords, direct database links, or automatic access to all three platforms. An EGID customer token cannot authorize EGID3 or EGID0 operations. An EGID3 professional token cannot authorize customer-private or executive functions. EGID0 access requires a separately verified privileged identity and step-up authentication.

## 3. Platform boundaries and data ownership

| Platform | Owns | Must not own |
|---|---|---|
| EGID | Customer profiles, customer requests, bookings, customer-visible case status, and customer communication preferences | Professional private credentials, privileged grants, executive secrets |
| EGID3 | Professional profiles and applications, credential-review status, assignments, work records, deliverables, and professional access scopes | Customer authentication secrets, unrestricted customer records, executive control-plane secrets |
| EGID0 | Executive identities, privileged grants, governance policies, approval records, audit oversight, platform configuration, and authorized aggregate indicators | Customer or professional passwords, ordinary customer sessions, unrestricted copies of operational records |
| Integration layer | Minimal routing metadata, verified service identities, event correlation, and narrowly scoped API contracts | A universal credential or unrestricted data warehouse |

Where a workflow spans platforms, each platform remains the authoritative owner of its own records. Data is exchanged through approved APIs or minimized events, not unrestricted cross-database queries.

## 4. Identity and authorization

Use role-based access control (RBAC) combined with resource- and attribute-based constraints (ABAC). Every grant identifies the principal, action, resource, scope, grantor, reason, expiry/review date, and revocation state.

Professional categories:
- Contractor
- Engineer
- Expert
- Consultant
- Department manager
- Project manager

Submitting a professional application does not grant a role. Approval, identity verification, provisioning, assignment, suspension, and revocation are controlled workflows. A project manager sees assigned projects only; a department manager sees the assigned department only; specialists see only assigned cases and deliverables.

EGID0 privileged identities are provisioned through a verified out-of-band owner process. No public administrator registration is permitted. Require MFA/passkeys, step-up authentication for sensitive actions, short-lived sessions, session revocation, least privilege, and append-only audit events. UI hiding is never an authorization control.

## 5. EGID0 application scope

This repository is dedicated to the senior-management application. Its eventual modules may include:
- Executive overview and organization-wide indicators
- Governance, policy, and approval workflows
- Platform and department oversight
- Access grants, role reviews, and revocation
- Security events, audit search, and incident oversight
- Financial and operational summaries with source-level permissions
- Strategic recommendations and human-approved AI outputs
- Controlled configuration of public catalogues and cross-platform workflows

EGID0 must not expose customer self-service or professional task-work navigation. Where management needs to inspect a customer or professional case, the interface calls a narrowly scoped server-side management API and records the access reason and audit event.

## 6. Security and recovery requirements

- Separate application deployments and domain entry points for EGID, EGID3, and EGID0.
- Separate authentication audiences and authorization policies; privileged administration has a dedicated identity boundary.
- Server-side API gateway; no service-role keys, database passwords, signing secrets, or privileged tokens in browser bundles or public environment variables.
- Deny-by-default database policies and server-side scope checks.
- Rate limits, abuse detection, security alerts, and session/device inventory.
- Append-only audit coverage for authentication, access grants, approvals, exports, sensitive reads, policy changes, and recovery operations.
- Independent encrypted, versioned backups with separate credentials and encryption-key custody.
- Documented RPO/RTO, integrity checks, and successful restore drills before production readiness.
- Dual approval for destructive actions, privileged changes, and production recovery where appropriate.

## 7. Migration from the current mixed application

The current codebase was initially built as a combined test application. Its existing customer, professional, and admin flows must not be assumed to satisfy the new three-platform separation.

Migration sequence:
1. Treat the three-platform model in this document as the canonical target.
2. Inventory existing routes, components, tables, policies, and workflows; classify each as EGID, EGID3, or EGID0.
3. Move customer journeys and guest discovery into the EGID application.
4. Move professional onboarding and work journeys into EGID3.
5. Retain only executive administration, governance, audit, and oversight in EGID0.
6. Replace direct cross-domain data access with versioned server-side API contracts and narrowly scoped service identities.
7. Establish distinct authentication audiences, session boundaries, and authorization tests.
8. Migrate data only through reviewed, reversible migrations with explicit ownership mapping and audit records.
9. Provision any additional hosting, identity, database, and recovery resources only after cost and security review.
10. Run cross-platform denial tests, privilege-escalation tests, RLS/API tests, secret scanning, and independent restore drills.

Do not delete or repurpose existing operational tables until ownership, dependencies, migration, and rollback have been verified. Until migration is complete, the current mixed code is a development baseline only—not proof that EGID0 is already an isolated executive portal.

## 8. Required negative security tests

- EGID customer sessions cannot call EGID3 professional or EGID0 executive APIs.
- EGID3 sessions cannot call EGID customer-private or EGID0 executive APIs without a separately authorized workflow.
- EGID0 privileged APIs reject customer and professional tokens.
- No user can self-assign professional, department, project, or executive permissions.
- Professionals cannot read unassigned cases, projects, or other professionals' private records.
- Department and project scopes are enforced server-side and in database policies.
- Revoked/suspended identities lose access after session revocation.
- Cross-platform service identities are limited to explicitly declared API operations.
- No privileged credential appears in a browser bundle, source map, or public environment variable.
- Recovery storage rejects all routine portal and application identities.
- Restore drills prove recovery without relying on the compromised application.

## 9. Current implementation status and release gate

The architecture above is an approved target, not a claim of completed implementation. The existing React application still contains mixed portal functions, and the current administration dashboard is not yet a separate deployed application or isolated control plane. Separate EGID and EGID3 repositories/deployments and independent identity/data boundaries must be verified before claiming full separation.

The existing EGID0 Supabase project and its migration history must be audited before assigning it exclusively to executive administration. Do not assume that its current tables or policies already match the new ownership model. Existing security findings and database-policy gaps remain release blockers until remediated and re-tested.

**Release rule:** Use demo data only. No production data, public launch, or security-certification claim until the three applications, identity boundaries, API authorization, database policies, monitoring, and independent recovery controls are implemented and independently verified.


## 10. Free-tier-only infrastructure policy

The user has explicitly required that any auxiliary branches, databases, hosting, or supporting services used for this project remain completely free. This is a hard cost ceiling, not a preference.

Verified current Supabase organization state:
- Organization plan: Free.
- Active projects: EGID0 and EGID1.
- Legacy EGID project: inactive/paused.
- The free organization currently has two active projects; do not pause, alter, or repurpose EGID1 to free capacity.
- Supabase cost quote returned USD 0/month for a new project, but the two-active-project limit prevents adding another active project under the current account state.
- Supabase Preview Branch cost quote returned USD 0.01344/hour. This is not free and must not be created under the user's zero-cost instruction.

Rules:
1. Before provisioning any external resource, verify its current plan, quota, usage charges, inactivity/suspension behavior, and data export/restore options from official documentation and/or the provider's actual cost quote.
2. Never treat a "free trial", credit, temporary promotion, usage-based service, or a spend cap as a guaranteed free plan.
3. Do not create a Supabase branch, database, project, storage bucket on a paid tier, domain, or hosted service if any usage can incur charges.
4. Prefer no-cost repository branches, local development databases, mock services, static fixtures, and self-hosted/open-source components where they meet security and reliability requirements.
5. A free auxiliary database may be used only after its zero-cost status, quotas, dormancy policy, export path, security controls, and operational suitability are verified. It must not be represented as an independent backup unless restore tests prove that capability.
6. Do not modify EGID1, do not pause it, and do not use its database, credentials, compute, or storage as a resource for EGID0 or EGID3.
7. Keep a resource register recording provider, purpose, owner platform, plan, verified cost, quotas, data classification, backup/restore path, and date last checked.
8. If a required isolation boundary cannot be implemented safely within the available free resources, document it as a blocker and continue with mocks/local environments. Do not weaken security or silently incur cost to make progress.

The current resource state does not permit an additional active Supabase project or a Supabase preview branch at zero cost. The next implementation work should therefore proceed in code, documentation, local/mock environments, and only those auxiliary providers whose zero-cost terms have been verified.


## 11. Human authority, execution, and AI operating model

The user's explicit operating decision is that **EGID0 retains complete human control at the senior-management level**. Automation and AI agents may support the organization, but cannot assume, transfer, or override this authority.

### Authority by platform

| Platform | Human authority | Automation and AI role | Approval boundary |
|---|---|---|---|
| **EGID0 — Senior management** | Senior management alone exercises top-level human control: strategy, policy, delegation, approval limits, exceptional decisions, and oversight across the organization | AI may prepare analysis, alerts, scenarios, summaries, and draft recommendations | No AI agent or EGID3 workflow may override an EGID0-reserved decision or change its authority matrix |
| **EGID3 — Execution and governance** | Department managers, project managers, reviewers, auditors, and authorized assistants perform human management, review, verification, and audit within delegated scopes | Agents assist with routing, completeness checks, evidence comparison, reminders, workflow orchestration, anomaly detection, and governance monitoring | Stages may advance automatically only where the EGID0-approved policy explicitly permits it; required human review/approval gates remain blocking |
| **EGID — Visitor and customer experience** | Human supervisors and department heads provide oversight and approve decisions assigned to their delegated authority | Customer-facing workflows are primarily operated automatically by AI agents: discovery assistance, intake structuring, classification, translation, status communication drafts, and routing | Human supervisor/department-head approval is required at the designated business decision gates; customer-facing automation cannot self-authorize restricted commitments |

### Decision and workflow lifecycle

1. **EGID0 defines the control plane:** approved policies, role/scope matrix, delegation limits, approval thresholds, escalation rules, AI permissions, and reserved decisions.
2. **EGID3 organizes execution:** tasks are assigned to accountable managers, reviewers, auditors, assistants, and execution teams. It verifies required fields and evidence and records human review.
3. **EGID operates the customer journey:** agents receive structured customer inputs, guide the customer, classify and route requests, and provide permitted service updates.
4. **Automatic progression is policy-bound:** workflow engines may move a case to the next eligible stage only when all machine-verifiable conditions are satisfied and no human approval gate is pending.
5. **Human approvals are explicit events:** record the approving identity, role, delegated scope, decision, timestamp, evidence/version reviewed, and any conditions or rationale.
6. **Escalation returns to humans:** uncertainty, conflicting evidence, high-risk cases, policy exceptions, complaints, financial commitments, access changes, or out-of-scope requests pause automation and route to the authorized human.
7. **AI remains assistive:** agents cannot create their own permissions, approve their own output, alter policy, bypass audit, impersonate a human approver, or conceal uncertainty. Record agent identity/version, inputs or references, output, confidence/limitations where available, and human disposition for consequential recommendations.

### Non-negotiable controls

- EGID0 is the sole top-level human authority and control point; its privileged actions require dedicated authentication, least privilege, and auditable approval.
- EGID3 is the operational management, human review/audit, and governance-assistance layer—not a substitute for EGID0 authority.
- EGID is automation-first for customer operations, but remains bounded by human-approved policies and designated human decision gates.
- The approval matrix must specify which decisions are reserved to EGID0, delegated to EGID3 roles, or handled by EGID supervisors/department heads.
- No automatic transition may be interpreted as approval of a decision that policy reserves for a human.
- Every automated transition, human review, approval, rejection, override, and escalation must be traceable and replay-safe.
- AI-generated text shown as an official platform response must pass the applicable human approval gate; official customer responses remain written.
- Emergency stop and agent/workflow suspension must be available to authorized humans, with a complete audit trail.
- The detailed matrix and workflow state machines must be implemented and tested before production use; this document records the target model, not a claim that those controls already exist.
