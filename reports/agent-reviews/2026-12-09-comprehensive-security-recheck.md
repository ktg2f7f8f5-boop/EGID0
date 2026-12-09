# EGID0 — Comprehensive Architecture & Security Re-check

- Date: 2026-12-09 (UTC)
- Reviewer/model: ChatGPT GPT-6
- Reporting branch: `audit/initial-baseline`
- Audit branch HEAD before this report: `457eeb9e1138932bee1e830e8b18c3c1c2a23742`
- Current main HEAD observed: `0c50e3f5641d584950c5e00a498ae027a018b543`
- Frappe PR #57 head: `19db24783a8125e2d8980fca6a8043711bf91bfe`
- Frappe PR #58 head: `35805b78d5325b98cf97bc235596bd0d158019c4`
- Scope: EGID0 only. EGID1 was not accessed or modified.

## Executive decision

**Do not approve, merge, deploy, or use this architecture with real customer data yet.** The review found a high-priority direct-document authorization failure in the Frappe runtime matrix, a mutating whitelisted API that accepts unsafe HTTP methods by default, unresolved owner-controlled PostGIS findings, non-replayable Supabase migration history, and major unimplemented platform controls. The uploaded standalone HTML is a local/demo prototype and must not be treated as an authenticated production portal.

This is a source/configuration and CI review, not a penetration test or security certification.

## Findings

### P1 — Frappe direct-document authorization test fails across organizations

Evidence:
- `frappe_app/egid_core/permissions.py:124` — `industrial_project_has_permission`.
- `frappe_app/egid_core/permissions.py:245,262` — project phase/task document permission hooks.
- `frappe_app/egid_core/hooks.py:16-40` — list-query and document hooks registration.
- `frappe_app/egid_core/tests/test_service_request_permission_integration.py:251`.
- GitHub Actions Frappe compatibility run #75: both matrix jobs failed. Frappe 15/MariaDB 10.11 ran 37 tests and failed the assertion that a customer from organization one must be denied direct read of project two. Frappe 16/MariaDB 11.8 failed the same assertion. In both cases, list filtering showed only project one, but `project_two.has_permission("read", user=customer_one)` returned `True`.

Impact:
- Query/list filtering is not sufficient if direct-document permission checks permit access. This is a potential IDOR/BOLA path for organization-scoped project records. The REST resource endpoint must be tested directly as well.
- Equivalent negative direct-read tests are missing or insufficient for Organization, Investor Profile, Project Phase, Project Task, and internal-staff membership cases.

Required fix:
- Trace actual Frappe permission-hook invocation and why the project document check returns true.
- Add direct ORM and HTTP/API negative tests for every tenant-scoped DocType, including staff in a different organization and inactive membership.
- Do not weaken or remove the failing assertion to make CI green.

### P1 — Mutating Frappe API accepts GET/PUT/DELETE by default

Evidence:
- `frappe_app/egid_core/api.py:48-49` — `create_service_request` is decorated with bare `@frappe.whitelist()` and performs an insert.
- Upstream Frappe v15 `frappe/__init__.py` `whitelist()` defaults to GET, POST, PUT, DELETE when `methods` is omitted. Frappe v16 also defaults to GET, POST, PUT, DELETE, QUERY.
- `frappe_app/egid_core/api.py:28-29,99-100` — read-only endpoints also accept unnecessary methods by default.

Impact:
- A state-changing endpoint exposed to GET is unsafe for cookie-authenticated sessions and creates a CSRF risk. It also permits unintended method use.

Required fix:
- Restrict `create_service_request` to `methods=["POST"]`.
- Restrict public catalogue and request-list methods to `methods=["GET"]`.
- Add tests proving GET/PUT/DELETE are rejected for the mutating endpoint, POST succeeds only for authenticated EGID Customer sessions, and Guest/staff are denied.
- Add server-side intake rate limiting, request quotas, and abuse monitoring.

### P1 — Uploaded standalone HTML is not an authentication/security boundary

Source inspected:
`/mnt/data/EGID_Unified_UI_v4___بوابة_مصر_للتنمية_الصناعية___النسخة_التجريبية_المعتمدة 4.html`

Evidence:
- Lines 1222-1244: login lets the user choose a role in the browser.
- Lines 4016-4039: login checks identifier format and a minimum password length, then writes the chosen role to local state; it does not authenticate against a trusted identity provider.
- Lines 4041-4055: registration similarly creates local browser state with a user-selected role.
- Lines 3999-4007: owner credential hashes and SHA-256 verification are embedded in client-side JavaScript.
- Lines 3401 and 5751-5765: application state is stored in localStorage and full JSON backup import is supported.
- Lines 6701-6717: the so-called local vault derives its key from a user email/phone plus a hard-coded constant; this is not a protected secret-management design. The full application state is also saved separately in localStorage.
- Lines 4357-4404 and 7502-7538: user-entered Gemini/OpenAI keys are kept in sessionStorage and direct browser requests send prompt/context/history to external AI services.
- Lines 5191 onward: the document-upload handler stores document metadata in local state; it is not a protected server-side evidence upload.

Impact:
- Roles and owner access are simulated client-side. Static hashes can be inspected/offline-tested; local storage is not a trusted vault; API keys are exposed to page JavaScript; customer content can be sent directly to external providers.
- The prototype must never be connected to real customer data, used as an identity provider, or described as production-secure.

Required fix:
- Keep this file strictly as a clearly labelled synthetic demo.
- Use the server-authenticated React/Supabase or Frappe application for real sessions and authorization.
- Remove direct browser API-key entry/calls from any production-facing build; route approved AI tasks through a server-side gateway with scoped credentials, logging, quotas, and human approval.
- Do not treat client-side encryption, hidden controls, or local audit arrays as security controls.

### Critical — Live Supabase/PostGIS findings remain open

Evidence from the current engineering audit and read-only database review:
- RLS is disabled on `public.spatial_ref_sys`.
- Three `public.st_estimatedextent` SECURITY DEFINER overloads remain executable by PUBLIC, anon, and authenticated.
- PostGIS remains installed in the exposed `public` schema.
- The inspected objects are owned by `supabase_admin`.

Impact:
- These are owner/extension-managed exposure findings and a production release blocker.

Required fix:
- Obtain supported Supabase owner/Support remediation. Do not attempt blind ALTER, DROP, ownership changes, or extension relocation from the application role.
- Re-run Security Advisor, effective ACL checks, and PostGIS-dependent query tests after owner-level remediation.

### High — Supabase migration history is not reproducible from this branch

Evidence:
- Live migration ledger: 25 applied versions.
- Active migration directory on `audit/initial-baseline`: 9 SQL files in the recorded inventory.
- `reports/agent-reviews/2026-12-09-migration-reconciliation-gate.md` contains the version-by-version live ledger and safe reconciliation plan.

Impact:
- The repository is not currently a proven clean-install representation of the live database. Replaying or improvising missing migrations risks schema/policy drift.

Required fix:
- Obtain authoritative SQL for every applied migration, reconcile by version/content/checksum, replay the full chain in a disposable Supabase environment, and compare schema, policies, grants, triggers, indexes, functions, and storage policies.
- Keep production Supabase read-only until a separately approved release process.

### High — Frappe foundation is not the complete EGID application

Evidence:
- `frappe_app/egid_core/api.py` currently exposes only public catalogue, create service request, and list-my-requests endpoints.
- `docs/FRAPPE_PORTAL_INTEGRATION.md` explicitly says customer authentication, request submission/history, and identity federation are not migrated to Frappe.
- PR #57/#58 remain draft. PR #58 is stacked on PR #57, not on main.
- PR #57 review records already identify incomplete brokerage/deal/commission, booking/payment, admin queues, dictionary, notifications, and communications workflows.

Impact:
- React remains primarily Supabase-backed. Frappe is currently an optional public-catalogue/back-office pilot, not the system-of-record for the whole platform. Do not enable dual writes or assume identity federation exists.

Required fix:
- Approve a data-ownership map per business aggregate before implementing more modules.
- Define trusted identity federation and session exchange before moving customer workflows.
- Add an outbox/idempotency/reconciliation design before cross-system writes.
- Build modules behind explicit server-enforced lifecycle state; no module registry/state enforcement was found in the live Supabase schema.

### Medium — Audit event immutability is incomplete

Evidence:
- `frappe_app/egid_core/doctype/audit_event/audit_event.py:9-20` guards `before_insert` using an in-process flag.
- The controller has no explicit update/delete lifecycle guard or database-level append-only protection.
- The DocType permissions deny ordinary write/create/delete, but privileged server code can still use bypass paths.

Required fix:
- Define the threat model for privileged administrators and server code.
- Add update/delete denial at the document lifecycle boundary and database-level controls where supported.
- Log access to sensitive recordings, exports, role changes, approvals, and privileged operations.
- Test ordinary API, import, background-job, and privileged-code bypass paths.

### Medium — Audio evidence lifecycle remains incomplete

Evidence:
- The voice bucket is private and scoped to user paths; the admin UI uses a 60-second signed URL.
- No scheduled retention/deletion automation or voice/transcript access audit trigger was found in the recorded audit.

Required fix:
- Implement approved retention and deletion lifecycle, orphan cleanup, access audit events, and signed URL expiry tests before real sensitive audio is accepted.
- Keep external transcription disabled until privacy/legal and provider controls are approved.

### Medium — CI and supply-chain evidence are incomplete

Evidence:
- General CI #507 passed on PR #58 head: 54 Node tests passed, Frappe static/DocType validation, packaging, TypeScript/Vite build, and artifact packaging passed.
- Frappe compatibility #75 failed both Frappe 15 and 16 jobs as described above.
- `package.json` has no lockfile reference and CI uses `npm install`; no dependency audit, secret scan, or browser E2E workflow is evidenced in the inspected CI.

Required fix:
- Commit and review a lockfile, use `npm ci`, add dependency/secret/static-analysis checks, and browser E2E across mobile/tablet/desktop.
- Run isolated Supabase RLS/Storage integration tests with anon, customer A, customer B, staff, and admin identities.
- Treat skipped/unavailable suites as NOT RUN.

## Codex review status

- Independent review requests were posted on PR #57 and PR #58, including explicit security-review requests.
- At the last check, code review status was still running and the security-review status had not yet been populated. No completed clean Codex security review is claimed.
- PR #58 was given a review comment recording the Frappe #75 failure and the whitelisted-method issue.

## Test evidence

- GitHub Actions general CI #507: PASS on `35805b78d5325b98cf97bc235596bd0d158019c4`.
- GitHub Actions Frappe compatibility #75: FAIL on both matrix jobs; 37 tests each, same direct-project permission assertion.
- Local `npm test`, `npm run build`, and local Bench tests: NOT RUN in this review context because no EGID0 checkout/Bench runtime is mounted.
- No penetration test, browser E2E, isolated Supabase replay, or cross-account Supabase RLS integration run is claimed.

## Required build sequence

1. Stop feature expansion until direct-document authorization and unsafe Frappe HTTP methods are fixed.
2. Obtain completed Codex code and security reviews against the exact final commit.
3. Re-run Frappe 15 and 16 runtime matrices; require all positive and negative tenant tests to pass.
4. Complete the Supabase migration reconciliation and PostGIS owner remediation in approved isolated/owner-managed processes.
5. Agree the data ownership and identity-federation architecture; implement module lifecycle enforcement.
6. Add audio retention/access auditing, rate limiting, MFA/privileged access evidence, dependency scanning, and browser E2E.
7. Only then continue the remaining domain modules and prepare a release candidate.

## Integrity

- No source-code changes were made to PR #57 or PR #58.
- This report is documentation-only on `audit/initial-baseline`.
- No merge or deployment was performed.
- No production Supabase schema, policy, storage, user, role, secret, or data was changed.
- EGID1 was not accessed or modified.
- No real customer data or secrets were added.
