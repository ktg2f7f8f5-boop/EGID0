# EGID0 Portal, Identity, and Recovery Separation

**Status:** Approved architectural requirement; implementation is staged and not yet deployed.
**Scope:** EGID0 only. EGID1 must remain untouched.

## 1. Non-negotiable portal boundaries

EGID0 will have three distinct user-facing entry points and trust domains:

1. **Customer and guest portal** — public discovery, customer registration, customer requests, bookings, and customer-owned records. Guests remain read-only and cannot create business records.
2. **Professional workforce portal** — a separate sign-in and onboarding entry for experts, consultants, engineers, contractors, department managers, and project managers. It is not the customer registration form and does not grant access merely because someone submits an application.
3. **Administration and security portal** — a separate application surface and authentication boundary for the platform owner and explicitly authorized administrators. It is not linked from ordinary customer navigation and has no public registration.

The portals may share approved public catalogue data, but they must not share browser sessions or rely on front-end route hiding as an authorization control.

## 2. Target data and identity topology

| Boundary | Owns | Must not own |
|---|---|---|
| EGID0 operational data project | Public catalogue, customer profiles, customer requests, bookings, projects, service records, and business transactions | Admin passwords, recovery credentials, privileged policy secrets |
| Workforce identity and authorization project | Professional identities, applications, employment/contract status, department/project assignments, scoped staff permissions | Customer login credentials or unrestricted customer records |
| Administration control-plane project | Platform-owner/admin identities, privileged grants, policy registry, approval controls, security configuration, privileged audit events | Public guest identities, customer passwords, customer-facing session tokens |
| Independent recovery vault | Encrypted backups, recovery metadata, immutable snapshots, restore manifests and recovery evidence | Public API access or credentials embedded in either portal |

The current Supabase project named **EGID0** remains the operational/test project. A separate workforce project, control-plane project, and independent recovery vault are target architecture decisions, not resources already provisioned. Do not create billable infrastructure without presenting the actual quoted cost and obtaining the user's approval.

Cross-project operations must pass through a server-side API/gateway with narrowly scoped service identities. No service-role key, database password, signing secret, or control-plane credential may be shipped to a browser or placed in a Vite public environment variable. The customer-facing client must never connect directly to the control-plane database.

## 3. Workforce onboarding and role model

The professional portal has its own entry point and application workflow. A person may request a professional category, but the requested category is only an application value; it is not an authorization grant.

Initial professional categories:
- Expert
- Consultant
- Engineer
- Contractor
- Department manager
- Project manager

Required lifecycle:
application_submitted -> identity_verified -> reviewed -> approved -> provisioned -> active
with explicit rejected, suspended, and revoked states.

Only an authorized administrator can approve an application, provision an account, assign scopes, change a role, or reactivate a suspended account. Registration must not let a user assign their own role, department, project, or permissions.

## 4. Authorization model

Use RBAC plus resource-scoped ABAC. Every permission grant must identify:
- principal and verified role;
- allowed action (read, create, update, approve, publish, export, assign, administer);
- resource scope (department, project, case, company, property, or record);
- grantor, reason, creation time, expiry/review date, and revocation state.

A role name alone is not sufficient to authorize access. A project manager sees only assigned projects; a department manager sees only the assigned department; an expert/consultant/engineer/contractor sees only explicitly assigned cases or deliverables. Finance and operations permissions remain separately scoped.

The platform owner retains overall control, but sensitive actions require step-up authentication and, where appropriate, dual approval. Enforce authorization server-side and in database policies. Never use user-editable user_metadata or a client-supplied role field as an authorization source. Use server-managed claims or verified server-side grants, and account for token refresh/revocation latency.

## 5. Administration security controls

- Separate administration hostname/application and separate identity tenant from customers and workforce users.
- No public admin signup; owner bootstrap is a documented, verified, out-of-band operation.
- Mandatory MFA/passkeys for administrators; step-up verification for permission changes, exports, recovery, and security settings.
- Short-lived sessions, refresh-token rotation, immediate session revocation, device/session inventory, rate limits, and alerting.
- Append-only audit trail for login failures, role changes, access grants, approvals, exports, sensitive-record access, and recovery operations.
- Deny by default; least privilege; explicit resource scope; periodic access recertification.
- Administrative access must remain available through a controlled recovery procedure if the customer portal is compromised.

## 6. Backup and disaster recovery isolation

The recovery vault is separate from the operational and control-plane projects, uses separate credentials and encryption-key custody, and is not accessible to ordinary customer, workforce, or routine application identities.

Required controls:
- encrypted, versioned, immutable/offline-capable backups;
- independent backup credentials unavailable to application runtimes;
- documented RPO/RTO targets approved before production;
- restore manifests and integrity verification;
- scheduled restore drills in an isolated environment;
- dual-control approval for destructive recovery or production restore;
- incident playbook for customer, workforce, control-plane, and provider-account compromise.

A backup is not considered verified until a restore test succeeds. A second database alone is not a recovery plan.

## 7. Required negative security tests

Before any real customer data:
- guest cannot create a request, booking, interest record, or professional application;
- customer credentials/session cannot open workforce or admin APIs;
- workforce credentials/session cannot open customer-private records unless a scoped assignment permits it;
- expert cannot read another expert's cases or profile drafts;
- project manager cannot access unassigned projects;
- department manager cannot cross department scope;
- staff cannot promote themselves or alter their own role/scope;
- admin portal rejects customer/workforce tokens;
- customer and workforce portals reject admin-only tokens for control-plane operations;
- revoked/suspended users lose access after session revocation;
- no browser bundle contains privileged credentials;
- recovery vault rejects all portal/application identities;
- restore test proves recovery without relying on the compromised operational app.

## 8. Current-state findings and implementation blockers

The current EGID0 application still uses a single React application shell. Its admin dashboard is a section within App.tsx, and its current role lookup reads platform_ownership and user_roles in the operational EGID0 project. The current user_roles constraint only includes platform_owner, platform_admin, operations, finance, expert, and client; the professional categories and resource scopes above are not yet implemented.

Therefore, the current admin dashboard is **not yet an independent administration portal or isolated control plane**. The current guest-mode changes do not change that fact.

The live EGID0 Security Advisor currently reports a **critical** finding: RLS is disabled on public.spatial_ref_sys. It also reports three PostGIS public.st_estimatedextent SECURITY DEFINER overloads executable by anon and authenticated, plus PostGIS installed in the exposed public schema. These extension-owned findings require supported owner-level remediation and re-verification. Do not apply a standalone RLS change that could break spatial lookups.

The project currently has no Auth users according to the latest engineering audit, so multi-account authorization, owner bootstrap, and cross-portal denial tests remain unverified.

## 9. Delivery sequence

1. Keep the guest-discovery work isolated on its feature branch; do not merge or publish without release checks.
2. Create independent workforce and administration application entry points and route boundaries.
3. Implement workforce application, invitation, verification, approval, suspension, and scoped-role workflows.
4. Design the server-side gateway and project-to-project trust model.
5. Provision separate workforce and control-plane Supabase projects only after cost review and explicit approval.
6. Implement control-plane grants, audit events, MFA, session revocation, and owner recovery.
7. Establish the independent recovery vault and pass restore drills.
8. Resolve current PostGIS findings through the supported Supabase owner path.
9. Run cross-portal, cross-user, privilege-escalation, RLS, API, session, backup, and independent penetration tests.
10. Only then consider real data or production deployment.

**Release rule:** No production data, public launch, or claim of security certification until the above controls are implemented and independently verified.
