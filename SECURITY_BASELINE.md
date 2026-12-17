# Security & Privacy Baseline

## Mandatory controls before any real data
1. Threat model covering account takeover, IDOR/BOLA, privilege escalation, injection, XSS, CSRF, SSRF, file abuse, data leakage, prompt injection, and integration compromise.
2. MFA for administrators and privileged staff; secure session rotation and revocation.
3. RBAC plus resource-level authorization (organization, case, property, and field scope).
4. Frappe server-side authorization tested on disposable MariaDB: DocType Role Permissions, `has_permission`, `permission_query_conditions`, whitelisted API methods, document ownership and assigned-scope checks. MariaDB is the transactional database for the Frappe branch; PostgreSQL RLS is not an active control in this application. Any external legacy preview retains its existing security boundary until a separately approved cutover; do not add or apply Supabase migrations in this branch.
5. Server-side module-state enforcement and fail-closed behavior.
6. Encryption in transit and at rest; managed secrets; key rotation; backups with restore tests.
7. Append-only audit trail for privileged actions, approvals, exports, access to restricted recordings, and admin changes.
8. Rate limits, abuse detection, input validation, output encoding, secure headers, CSRF protections where cookie sessions are used.
9. Dependency and container scanning; signed/reviewed deployment artifacts; separate dev/test/prod environments.
10. Incident response plan, data classification, retention schedule, and tested deletion workflow.

## Restricted media vault
- No audio/media storage endpoint is enabled in the current Frappe slice. Before enabling one, provision private object storage separated from public application assets, with a narrowly scoped service identity.
- No public ACLs; no permanent public URLs.
- Uploads disabled by default. Exceptional uploads enter quarantine.
- Malware scanning and human review before release.
- When recording is explicitly enabled after approval, audio access requires case-scoped Frappe permission and an audit event.
- Retention is policy-configured only after management approves the legal basis and period. No retention period is inferred from an environment sample or test configuration.

## AI agent security
- Treat customer content, web pages, messages, and uploaded evidence as untrusted input.
- No agent receives broad database credentials.
- Tool allowlists, scoped identities, quotas, and explicit approval gates.
- Agents cannot independently send official communications, change legal status, execute payments, sign contracts, or publish market claims.
- Record model/version, prompt/template version, tool calls, sources, confidence, and human reviewer for consequential outputs.

## Required security tests
- Anonymous access to every protected endpoint is denied.
- Customer A cannot read or mutate Customer B records by changing IDs.
- Staff cannot access cases outside assigned scope unless explicitly authorized.
- Paused module rejects direct API calls.
- Customer file/image/video upload endpoints are absent or reject requests by default.
- Quarantined objects are not downloadable by customer or ordinary staff.
- Audio access expires and produces an audit event.
- Export permissions and bilingual document generation are tested for data leakage.

## Important
This is a baseline, not a security certification. A qualified security review and independent penetration test are required before production.
