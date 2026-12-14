# EGID0 — Technical Continuation Audit

Audit date: 2026-12-12  
Branch reviewed: `EGID-UNIFIED-FRAPPE-CORE`  
Reviewed branch head: `6b9600e434c17cd284e534aea9503833e238b735`  
Repository: `ktg2f7f8f5-boop/EGID0`

## Scope and protection

- The repository is currently public.
- The reviewed branch exists and points to the commit above.
- No repository visibility, default branch, production branch, or Pages settings were changed during this audit.
- EGID1 and `main` were not modified.
- No external Codex or Grok review was run in this session. Their reports must not be represented as fresh independent sign-off.

## Verified delivery signals

- GitHub Actions run `48901985316` for the reviewed commit completed successfully: EGID Unified Core static checks.
- GitHub Pages deployment run `48901984289` for the same commit completed successfully.
- The current CI output records 109 passing tests and no failures.
- This confirms CI and the Pages deployment job, not visual browser QA, authenticated user journeys, or production readiness.

## Critical architecture finding — two frontend entry points

The repository currently contains two separate frontend implementations:

1. **Published Pages entry point:** root `index.html` (approximately 889 KB), a standalone Arabic RTL HTML application with inline scripts. It has no React root element and no module script. Pages currently serves this root document.
2. **Separate React/Vite application:** root `App.tsx`, `main.tsx`, `styles.css`, and Vite configuration. The React application is built by CI but is not the current Pages entry point.

The Frappe adapter at `frontend/egid-frappe-client.js` is covered by unit tests but is not imported by the currently published standalone HTML or the React app entry point. Therefore the presence of the adapter and Frappe scaffold does **not** mean the live preview is connected to Frappe.

**Decision:** Do not replace the published entry point or redirect Pages to Vite `dist` until the React app has passed a full route/interaction audit and visual acceptance. Keep the current preview stable while consolidating deliberately.

## Frappe Core status

- The custom Frappe app scaffold, DocTypes, API modules, API contract, and browser adapter are present.
- No deployed Frappe bench/runtime or MariaDB instance was verified.
- No live Frappe API integration or authoritative Frappe-backed persistence was verified.
- Treat Frappe Core as a scaffold / implementation track, not a live backend.

## Test and security interpretation

- The existing static tests parse inline JavaScript and check the Arabic RTL shell, themes, map-link affordances, PWA manifest icons, and service-worker shell paths.
- The adapter tests check same-origin credentials, CSRF header handling, and HTTP error propagation.
- These tests do not exercise the app in Safari/Chrome, do not validate every visible control, and do not prove backend authorization or persistence.
- The legacy root HTML contains a substantial set of inline scripts and dynamically generated markup. A regex scan of the complete source sees repeated IDs inside script/template strings; a separate scan of static markup outside script blocks found no duplicate static IDs. Do not use a raw source-wide ID count as proof of duplicate live DOM nodes.
- A Content Security Policy is present in the root HTML. Review its allowed origins whenever external resources or integrations are added; do not weaken it casually.


## Additional security finding — legacy client-side owner verifier

The published standalone HTML contains a hard-coded SHA-256 owner verifier and client-side code that can set the local application role to admin when the supplied value matches. The verifier is not a plaintext password, but it is shipped to every visitor and the resulting role is controlled in the browser. It must therefore be treated as a **demo convenience only**, not authentication or authorization. A visitor can inspect or modify client-side state and code.

- Do not place real customer records, confidential offers, internal documents, payment data, or privileged actions behind this client-side gate.
- Before any real administrative workflow is enabled, remove the local verifier path and require server-side authentication plus server-enforced role/ownership checks for every privileged API and database operation.
- Do not simply replace the hash with another browser-side hash; that does not fix the trust boundary.
- Keep the visible demo/admin simulation clearly labeled as non-production until the server-backed path is live and tested.

This finding does not establish that a production secret has been leaked; it establishes that the current browser-side owner gate cannot protect real data or operations.

## Release blockers before promoting the React/Frappe path

1. Build a complete route and interaction inventory for the React application and compare it against the approved EGID experience.
2. Identify controls that are demo-only, local-storage-only, unavailable, or server-backed; label them accurately and remove fake success states.
3. Wire one vertical slice end-to-end: industrial asset submission → pending review → verifier approval → public publication → client inquiry. Enforce permissions on the server.
4. Deploy a real Frappe/MariaDB staging environment and run migrations, role/ownership tests, CSRF/session tests, and backup/restore checks.
5. Run phone/tablet/desktop and Arabic/English RTL/LTR browser QA, including iOS Safari safe-area and reload/offline behavior.
6. Obtain independent code review (Codex and Grok, if the user enables those agents) and record their actual findings and commit references.
7. Only after acceptance, change the Pages publishing source or move to a separate public hosting target.

## Private repository decision

Do not change the repository to Private until the public website has a verified deployment path that remains available after that change, and the connected GitHub integration has confirmed it can still read and write the private repository. Keep secrets, credentials, private customer data, and internal documents out of the public Pages artifact regardless of repository visibility.

## Next safe implementation sequence

1. Preserve the currently deployed standalone preview.
2. Audit React routes, navigation, forms, and state transitions; create a route-by-route parity matrix.
3. Close the highest-risk functional gaps before changing the published entry point.
4. Connect Frappe only after a staging runtime exists and its permission model passes tests.
5. Re-run CI and browser QA; then decide on public release and repository privacy.

This is a scoped engineering audit, not a penetration test, visual QA certification, or production-readiness approval.


## Follow-up performed after the audit snapshot

- Removed browser-shipped owner email/password SHA-256 verifiers from the public standalone preview.
- Replaced the credential prompt with an explicit local admin-preview action and a warning that it is not production authentication.
- Updated the preview smoke test to assert that owner hashes and password comparisons are absent.
- Corrected the GPT assistant deployment notes: page context contains only the allowlisted route key and language, not a page heading.
- Latest static checks: 109/109 tests passed.
- Latest GitHub Pages build and deployment completed successfully for the reviewed head.
