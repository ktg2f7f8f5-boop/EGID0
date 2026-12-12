# EGID0 — Full Readiness, Integration and Independent Review Report

**Audit date:** 2026-12-12  
**Working repository:** `ktg2f7f8f5-boop/EGID0`  
**Working branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Reviewed working head before the report artifact:** `22a7038d97c9edbc2addc3d8b4f72694f8533ff3`  
**Report artifact commit:** `8cb78d8634e6974fa66b8919d458ccd4dc333ad9`  
**Scope:** Current public Pages preview, current branch source, isolated Frappe foundation, related Frappe draft PR, recorded Codex activity, and Grok coordination evidence.  
**Protected scope:** `main` and EGID1 were not modified.

## 1. Executive assessment

The supplied V13 report is directionally correct that the public preview is not production-ready. Its statement that EGID0 is only a completed frontend with no backend code, no i18n, and no CSRF controls is too absolute and partly outdated.

The evidence supports three separate maturity states:

1. **Public preview:** a large standalone HTML application with synthetic/local browser state, Arabic/English switching, RTL/LTR direction, role-shaped navigation, a PWA manifest/service worker, and optional Frappe adapter scripts. The default Frappe base URL is empty, so the live server bridge is dormant in the published preview unless configured.
2. **Current working branch Frappe slice:** a real custom Frappe app and server endpoints exist for industrial assets, asset inquiries, role-derived context, health, and the GPT assistant. The DocType footprint on this branch is two primary business DocTypes. This is a limited vertical slice, not the complete EGID platform. No live Frappe host/database has been provisioned or proven.
3. **Separate Frappe foundation draft PR #63:** a larger implementation exists on `codex/egid-core-frappe-mariadb-main-sync`, with 12 DocTypes, organization membership, service requests, consultation bookings, and payment references. It remains an open draft and is not the deployed Pages implementation. Its React client is still Supabase-first for authentication and most writes; Frappe catalogue reads are selectively wired.

**Release classification:** Demo/preview ready with partial server integration code; not production-ready and not end-to-end operational.

## 2. Review of the supplied V13 report

| Supplied claim | Audit verdict | Evidence-based correction |
|---|---|---|
| Frontend is complete | Partly supported | A broad set of screens and workflows exists, but browser acceptance, full role portals, failure states and device QA remain incomplete. |
| Backend does not exist | Incorrect as a source-code statement; correct as a live deployment warning | Frappe app, DocTypes, APIs and adapters exist. No live Frappe/MariaDB site or production endpoint is configured. |
| All data is hardcoded | Partly correct | The public preview contains synthetic catalogue/demo data and local browser state. Separate React and Frappe branches also contain real backend adapters and data contracts. |
| Admin changes are stored in localStorage | True for preview-only state; not a production admin system | The local admin UI is not owner authentication. Browser-shipped owner hashes were removed in the latest preview security pass. |
| Investor/expert/broker roles are absent | Too broad | The preview has role-shaped views and the React app includes expert profile and brokerage workflows. The role-specific operational portals and server-enforced permissions are not complete across all modules. |
| RBAC is superficial | True for the standalone preview; incomplete overall | The preview role selector is not a security boundary. Frappe has server-side role checks and, in PR #63, organization-membership checks; full end-to-end role coverage remains incomplete. |
| i18n is not present | Incorrect | Arabic/English strings, language controls, and RTL/LTR switching exist in the standalone page and React app. Translation completeness and bilingual print/export QA are not certified. |
| CSRF protection is absent | Incorrect as a code-level statement; live validation remains pending | The Frappe browser client sends the Frappe CSRF token on POST requests. This audit also restricted server endpoints to explicit GET or POST methods and added regression tests. A live Frappe session/CSRF test is still required. |
| PWA is not implemented | Incorrect | A web manifest and service worker exist. Installability, update behavior, offline behavior and iOS acceptance have not been fully tested. |
| Performance is 9/10 | Not established | Fast static preview loading is not a performance benchmark. No authenticated backend latency, load, or Core Web Vitals acceptance is recorded here. |

## 3. Current public preview and UI

### 3.1 Confirmed capabilities

- Standalone root `index.html` is the current Pages entry point; it is approximately 891 KB of HTML/embedded application code.
- Dark/light theme controls exist.
- Arabic/English language switching exists, with `document.documentElement.dir` set to RTL/LTR.
- A glossary/dictionary surface exists.
- A role matrix exists in the standalone preview, including Guest, Investor, Asset Owner, Service Provider, Accountant, Engineer, Supervisor, Manager and Admin-shaped roles.
- The React application has ten registered sections: overview, sectors, experts, properties, services, requests, projects, bookings, dictionary and admin.
- The manifest and service worker exist; the service worker caches the application shell and provides an offline navigation fallback to the cached HTML.
- Google Maps URL fields are present in the industrial asset/project workflows.
- The Frappe client, Frappe workflow bridge and GPT assistant UI scripts are loaded by the standalone HTML.

### 3.2 UI limitations

- The standalone HTML is a large, layered single-file implementation with multiple appended version/feature sections. It needs a maintainability/refactoring pass after behavior is frozen.
- Local preview state is browser-local and is not a durable multi-user record store.
- The React app in this working branch still imports and uses Supabase for its authentication and most data flows; it does not import the Frappe client in this branch.
- No evidence in this audit establishes complete browser acceptance for every visible button, form, modal, empty/error state, keyboard interaction, reduced-motion mode or safe-area layout.
- A design score such as 9/10 should not be treated as a verified QA result until a repeatable device/browser acceptance matrix exists.

## 4. Roles and authorization

### 4.1 Preview role matrix

The standalone preview has role-shaped navigation and local role switching. These features are useful for demonstrating journeys but are **not authorization**. A visitor can manipulate browser state; therefore local role state must never guard confidential records, payments, owner operations or privileged writes.

The latest preview security remediation removed browser-shipped owner password hashes and replaced the owner entry with an explicitly labelled local admin UI preview. This improves honesty and removes a credential-verifier exposure, but it does not create a secure owner login.

### 4.2 Frappe authorization

On the current working branch, Frappe role checks are implemented for the industrial asset verification and brokerage inquiry slice. The server provides role-derived capabilities through the context endpoint and enforces role checks on review/queue actions.

The separate PR #63 expands this with:
- Organization and Organization Member records.
- Customer-owned service requests.
- Organization-scoped list and direct-document access.
- Consultation booking and payment-reference APIs.
- Finance/Operations review separation and a separate audited booking-confirmation action.

This is meaningful backend work, but it is not yet the complete EGID RBAC model. Investor, external expert, brokerage, finance, operations and administrator journeys still need a consolidated permission matrix covering every DocType, API, field, file and state transition.

### 4.3 Required acceptance

- Verify owner bootstrap through a controlled server-side process.
- Test Guest, Investor/Customer, Asset Owner, External Expert, Brokerage Officer, Finance, Operations, Verification Officer, Project Manager and System Manager.
- Test both list-query filtering and direct-document reads.
- Test cross-user and cross-organization IDOR denial.
- Verify sensitive fields (internal notes, internal assessments, payment review notes, audit events) are hidden from customer-facing reads.
- Verify every write is authorized on the server, independent of hidden buttons or local role state.

## 5. Backend and data status

### 5.1 Current working branch Frappe slice

Current-branch Frappe files include:
- `EGID Industrial Asset` DocType.
- `EGID Asset Inquiry` DocType.
- Public verified/published asset catalogue.
- Authenticated asset submission and inquiry creation.
- Asset verification, publication pause/resume, review queue and brokerage inquiry queue.
- Context and database-health endpoints.
- GPT assistant endpoint and bilingual EGID knowledge base.

The current branch's frontend bridge supports the industrial asset/inquiry path and the GPT assistant. The server URL is configured through `EGID_API_BASE`; its checked-in default is empty. Therefore no real Frappe requests are sent by the public preview by default.

### 5.2 Separate draft PR #63

PR #63 is the current larger Frappe foundation candidate:
- 12 DocTypes are present, including Organization, Organization Member, Investor Profile, Industrial Property, Industrial Project, Project Phase, Project Task, Service Request, Expert Provider, Consultation Booking, Payment Reference and Audit Event.
- API methods include public catalogue, service request creation/listing, organization resolution, consultation booking creation/listing, payment-reference submission/listing/review, booking amount setting and separate confirmation.
- The client adapter is optional and explicitly preserves Supabase as the active backend until a Frappe site and identity federation are acceptance-tested.
- React uses Frappe for selected public catalogue reads when explicitly enabled. Auth and most writes remain Supabase-backed; the React app is not fully migrated to Frappe.
- Brokerage mandate, negotiation, offer, deal and commission workflows, notifications, approved communications, full dictionary/admin operations and remaining portal workflows still need Frappe coverage.

PR #63 is open and draft; it is not the public Pages release.

### 5.3 Production data

No live Frappe/MariaDB deployment, reverse proxy, backup/restore process, production domain, or confirmed authenticated endpoint was verified. Do not enter real customer data or treat preview-local records as operational EGID records.

## 6. Security review and remediation performed in this turn

### 6.1 Frappe HTTP method boundary

The current branch had state-changing asset/inquiry endpoints decorated with generic `@frappe.whitelist()`. A state-changing whitelisted method should not accept GET. This is a real source-level hardening gap.

**Implemented on `EGID-UNIFIED-FRAPPE-CORE`:**
- Read-only endpoints are now explicitly GET-only:
  - `list_published`
  - `list_review_queue`
  - `list_inquiries`
  - `get_context`
  - `get_health`
- State-changing endpoints are now explicitly POST-only:
  - `submit_asset`
  - `submit_inquiry`
  - `review_asset`
  - `update_inquiry`
  - `publish_asset`
  - `pause_asset_publication`
  - GPT assistant `ask` was already POST-only.
- Added regression tests that assert the method allowlists and explicit guest access.

This is a source/test-level correction. A live Frappe session test must still prove GET rejection, POST CSRF enforcement and valid-token POST success.

### 6.2 Other security findings

- Preview owner access: browser password hashes removed; local admin mode remains demo-only.
- Frappe adapter: same-origin restriction, session cookies, CSRF token on writes, bounded request timeout.
- Asset publication: public listing filters for Verified + Published records.
- Inquiry creation: requires authenticated session and a verified/published asset.
- GPT assistant: API key is expected server-side; page context is restricted to route key and language; no full page DOM/customer record is sent.
- Internal-field permission levels and organization membership controls are present in the larger PR #63 foundation and were previously reviewed in PR #57.

### 6.3 Unresolved release security gates

- Supabase PostGIS Security Advisor issues #35 and #36 remain open in repository tracking. The recorded blocker is ownership of `spatial_ref_sys` and PostGIS SECURITY DEFINER overloads by `supabase_admin`; ordinary application migrations cannot safely remediate this. The user previously deferred GIS work, so this need not block the static demo, but it remains a release gate before production use of the affected Supabase project.
- Owner bootstrap and authenticated multi-account tests are not verified against a deployed production-like environment.
- Voice/audio retention, deletion, orphan cleanup and access-event audit are not fully certified. The earlier Codex audit also noted that client-side MIME/size/duration checks do not prove server-side Storage/RLS enforcement.
- Payment references must never be treated as proof of payment. Manual Finance verification and a separate Operations booking confirmation remain required.
- Global duplicate bank-reference detection across different bookings remains a follow-up item in the PR #57 review notes.
- No penetration test, backup restore test or live security-advisor clearance is attached to the current release.

## 7. Internationalization and PWA

### Internationalization

**Implemented in source:** Arabic/English language controls, direction switching, bilingual copy/data fields and a dictionary surface.

**Not certified:** complete translation coverage, mixed Arabic/English names, numbers/dates, PDF/Excel print output, page breaks, accessibility labels and device behavior. Therefore the supplied report's “i18n = 0” is inaccurate; “bilingual foundation exists, full acceptance pending” is the correct status.

### PWA

**Implemented in source:** `manifest.webmanifest`, icon declarations, service-worker registration and shell caching.

**Not certified:** iOS Add to Home Screen, Android install prompt, service-worker update lifecycle, offline write queue, conflict resolution, push notifications or real offline data synchronization. PWA shell support exists; full offline application behavior does not.

## 8. Codex and Grok review evidence

### Codex

1. **Initial independent audit:** `reports/agent-reviews/CODEX-REVIEW.md` on `audit/initial-baseline`, commit `a257daa971e19c0f82ff3f99a71ed0667bf98eed`, audited base `7c2482e...`. It was source/documentation-only; `npm test`, `npm run build`, live Supabase checks and browser QA were not run. Findings included PostGIS, owner bootstrap/multi-account authorization, voice lifecycle, bilingual export/device QA and the limits of source-contract tests. This report is useful historical evidence, not a fresh review of today's head.
2. **PR #57 review:** Codex submitted actionable findings on the older Frappe foundation head, including cross-organization staff access, synthetic expert fallback, internal-note field exposure, GET-capable state-changing endpoint, missing test import, stale permission assertion and Frappe matrix workflow targeting. The repository records responses and resolved review threads with code/test evidence. This is meaningful prior review evidence.
3. **Current PR #63:** no submitted review was present when inspected. A fresh `@codex review` request was posted against exact head `912c9bb042f94e962ba187adf445dcc7943dc131`, with scope covering tenant isolation, API/CSRF, payment idempotency, rate limiting, catalogue isolation, React backend mode and DocType permissions. The GitHub Codex bot acknowledged the request and marked the review **running** on exact head `912c9bb` at 2026-12-12 00:08 UTC. No findings/completion result had been returned at the final check; do not represent it as completed yet.

### Grok

- Issue #17 is open and its coordination record says the Grok GitHub App was not authorized for the repository.
- No attributable `GROK-REVIEW.md`, Grok review submission, Grok commit or Grok acknowledgement was found in the inspected audit branch.
- The repository's own issue #17 explicitly says not to assume Grok access or claim a review until actual access and a report are evidenced.

**Conclusion:** Codex has prior review evidence and a new current-head review request is pending. Grok's review is **not verified and remains blocked by integration authorization**. No Grok recommendation is being invented or attributed.

## 9. Frappe compatibility matrix: current observed result

PR #63 latest observed head: `912c9bb042f94e962ba187adf445dcc7943dc131`.

Workflow: [Frappe compatibility run 48531504855](https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/48531504855)

- Frappe 15 / MariaDB 10.11: passed.
- Frappe 16 / MariaDB 11.8: failed, 62 tests, 5 errors.
- Captured stack traces show Frappe's built-in `frappe.core.doctype.user.user.throttle_user_creation()` raising `ValidationError: Throttled` while the integration test helper `_create_booking_staff()` creates synthetic User records. This is a test-fixture/environment failure path, not evidence that the EGID service-request Redis quota itself rejected those payment tests.
- A validation note was posted to PR #63 requesting that the test fixture isolate/patch the built-in Frappe user-creation throttle or reuse controlled test users, while retaining production throttling, then rerun both matrix jobs.

PR #63 must remain draft until Frappe 16 is green and the latest Codex review has been addressed.

## 10. Current branch automated validation

The current working branch has a separate static workflow:
- Python source compilation.
- DocType JSON validation.
- JavaScript adapter syntax checks.
- Node source/contract/smoke tests.
- Vite production build.

Latest observed run for the HTTP method hardening:
- [Static checks run 48903991739](https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/48903991739) on report commit `8cb78d8`: **112 passed, 0 failed**.
- [GitHub Pages build and deployment run 48903989772](https://github.com/ktg2f7f8f5-boop/EGID0/actions/runs/48903989772) on the same report commit: **build and deploy succeeded**.

These are not Frappe Bench runtime tests and do not prove a live browser/backend workflow.

## 11. Remaining work and release gates

| Priority | Work item | Current state | Acceptance evidence required |
|---|---|---|---|
| P0 | Frappe 16 / MariaDB 11.8 matrix | Failed on PR #63 test fixture throttle | Fix fixture isolation; rerun Frappe 15 and 16 successfully |
| P0 | Full React → Frappe backend migration | Partial catalogue adapter; Supabase remains primary for auth and most writes | Explicit backend mode, typed adapters for all workflows, parity tests, staging login and write tests |
| P0 | Deploy Frappe staging site + MariaDB | Not provisioned/verified | Install app, migrate, health check, same-origin/reverse-proxy, session/CSRF tests |
| P0 | Full organization/tenant isolation | Improved in PR #63; latest current-head independent review pending | Cross-tenant list and direct-document negative tests across all relevant DocTypes |
| P0 | Owner bootstrap and production authorization | Not verified live | Controlled owner grant and multi-role/multi-account tests |
| P1 | Brokerage lifecycle on Frappe | Not complete in PR #63 | Mandate, negotiation, viewing, offer, deal, commission APIs/DocTypes, state transitions and audit |
| P1 | Notifications and approved communications | Not complete | Event model, unread counts, official response approval and delivery tests |
| P1 | Voice/audio lifecycle | Incomplete/unverified | Storage/RLS, consent, server validation, signed URL, retention/deletion, access audit and orphan cleanup |
| P1 | Consultation/payment acceptance | Implemented in PR #63 draft; not deployed; Frappe 16 matrix red | Runtime owner scope, duplicate handling, Finance review, separate Operations confirmation |
| P1 | PostGIS Supabase findings | Open issues #35/#36; GIS previously deferred | Supported owner/Supabase remediation and fresh Security Advisor evidence before Supabase production |
| P1 | Arabic/English and PWA device QA | Source features exist; acceptance incomplete | iPhone, Android, tablet and desktop matrix; RTL/LTR, print/export, install/update/offline |
| P2 | UI interaction and accessibility audit | Not complete | Every visible action, focus, keyboard, screen reader, loading/error/empty states |
| P2 | Performance and recovery | Not benchmarked | Core Web Vitals/load tests, backup/restore drill and monitoring |

## 12. Recommended execution sequence

1. Keep the current Pages preview stable and clearly labelled as demo.
2. Complete the pending Codex review of PR #63; preserve findings and disagreements in a durable report.
3. Obtain Grok GitHub App authorization from the repository owner if a Grok review is still required. Until then, mark Grok blocked.
4. Fix the Frappe 16 test fixture throttle and rerun both compatibility jobs.
5. Complete a backend capability matrix and implement remaining Frappe workflows before switching the React app away from Supabase.
6. Provision a disposable/staging Frappe + MariaDB environment and run browser end-to-end tests with synthetic accounts only.
7. Verify owner/admin, customer, expert, brokerage, finance and operations roles across list, direct document, API, file and workflow transition paths.
8. Complete voice, payments, communications, notifications, bilingual export, PWA and device acceptance.
9. Only after all gates pass, request owner approval for an explicitly reviewed release/merge/deployment. Do not merge or promote automatically.

## 13. Scope and decision record

- Work performed in this turn is limited to `EGID-UNIFIED-FRAPPE-CORE`.
- Frappe API methods were narrowed to explicit GET/POST allowlists and regression tests were added.
- A fresh Codex review request and a Frappe 16 failure analysis note were posted to PR #63.
- No merge, production deployment, Supabase mutation, secret change or EGID1 access was performed.
- No claim is made that Grok has reviewed the repository or that GPT is live against a deployed Frappe server.
