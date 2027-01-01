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

## Automated programs (`egid_core/bot_shield.py`)
- AI crawlers and agents that name themselves are refused. After launch, `egid_allow_ai_crawlers` opens the public pages only, never the API.
- API keys and tokens are closed for every account, unless the server lists the account in `egid_api_users`.
- One address may make 300 API requests a minute and one signed-in account 600 (`egid_requests_per_minute`).
- The internal assistant answers 200 questions a day per account (`egid_assistant_daily_limit`).
- A stopped account loses every session and live connection (`account_sessions.py`, `frappe_app/realtime/handlers.js`). The database itself ends the session when `enabled` changes in any way (`session_permits.py`), and a write that was already running is not stored. Before and after: `docs/security/SESSION_RISKS_R1_R4.md`. The live part works with the Node server that `bench socketio` starts. Do not run Frappe's optional Python live server (`frappe.realtime.server`) until EGID has a handler for it.
- Refusals are written to `logs/egid_shield.log` in the site folder.
- A program that hides its name and uses a real browser passes the name list. A firewall with bot detection in front of the server, two-step sign-in and an independent penetration test are still required.
- The address of a visitor is counted from the end of `X-Forwarded-For` (`sign_in_guard.py`). Set `egid_proxy_hops` in `site_config.json` to the number of our own proxies: 1 by default, 2 behind a cloud firewall and the server's proxy. A number that is too high lets a visitor forge an address again. A number that is too low gives every visitor the address of a proxy, and a few wrong passwords then lock everyone out. Before launch, sign in from two networks and compare the addresses in the Activity Log. The application port must not be open to the internet.
- A two-step code signs in once.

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
