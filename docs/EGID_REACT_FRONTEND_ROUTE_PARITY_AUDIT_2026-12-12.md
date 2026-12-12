> **Publication-state correction — 2026-12-12:** The current `.github/workflows/pages.yml` builds the Vite `dist/` artifact but is triggered by `workflow_dispatch` only. Automatic deployment from `main` was deliberately stopped by commit `0c50e3f`. The last successful Pages run (48855763164) deployed `0c50e3f` at 2026-12-11 19:13 UTC, seven minutes before PR #65 merged as `52b8af`. The preview therefore does not contain the EGID-V3 merge or PR #66. Do not manually dispatch a deployment without explicit owner approval. The legacy standalone HTML and old service worker are not the active Vite deployment path.

> **Publication-state correction — 2026-12-12:** This audit records an earlier publication state. The current `main` branch contains a GitHub Pages workflow that builds the Vite `dist/` artifact; do not assume the old 896 KB standalone root HTML remains the active Pages entrypoint. A successful workflow is not browser acceptance. The legacy standalone file remains a historical/reference artifact, and the v29/RC6 HTML/ZIP remain frozen feature references. Do not change Pages source or publish a replacement without explicit release approval.

# EGID React Frontend Route Parity Audit

Audit date: 2026-12-12
Branch: `EGID-UNIFIED-FRAPPE-CORE`

## Scope

This document inventories the React/Vite application separately from the currently published standalone `index.html`. It is a source-level route audit, not a browser acceptance certificate.

## React section registry

The React application currently defines ten sections:

| Section | Purpose | Access / data boundary |
|---|---|---|
| `overview` | EGID dashboard and journey entry | Guest preview uses labelled synthetic/demo data |
| `sectors` | Industrial sectors and complementary industries | Static informational content |
| `experts` | Expert directory | Backend data when configured; demo fallback only when backend is not configured |
| `properties` | Industrial properties and brokerage entry | Guest preview is labelled demo; authenticated data path is separate |
| `services` | Service catalogue | Backend data when configured; demo fallback only when backend is not configured |
| `requests` | Client service requests and request-scoped messaging | Real requests require an authenticated session |
| `projects` | Client project files and lifecycle | Real project records require an authenticated session |
| `bookings` | Consultation booking and transfer-review status | Real bookings require an authenticated session; confirmation is admin-controlled |
| `dictionary` | Arabic/English terminology | Backend dictionary when configured |
| `admin` | Internal operations and approvals | Hidden from ordinary navigation and requires a verified owner/admin role |

## Navigation

- Desktop navigation is driven by the same `Section` union as the page renderer.
- Mobile primary navigation currently prioritizes: overview, properties, projects, services, and requests.
- Other registered sections are reachable through the mobile secondary navigation.
- The admin item is filtered unless `adminAccess` has been verified.

A new automated test, `tests/egid-route-parity.test.mjs`, checks that the TypeScript section union, navigation registry, guest-preview allowlist, mobile primary navigation, and rendered section branches remain consistent. It also asserts that admin is excluded from the guest allowlist and filtered behind verified access.

## Important publication boundary

The published GitHub Pages entry point remains the standalone root `index.html`. The React/Vite application is built and tested by CI but is not yet the Pages entry point. The Frappe adapter is not yet proven to be wired into either published entry point. Do not switch Pages to the React build until route/interaction, responsive, bilingual, and visual acceptance is completed.

## Verification still required

1. Browser QA for all ten React sections at phone, tablet, and desktop sizes.
2. Arabic RTL and English LTR review, including theme switching and iOS safe-area behavior.
3. Interaction audit for every visible action, form, modal, empty state, loading state, and failure state.
4. A deployed Frappe/MariaDB staging environment for authenticated requests, ownership, admin roles, and persistence.
5. End-to-end industrial asset submission → EGID review → approval → publication → client inquiry.
6. Confirmation that demo fallbacks never appear as live records when a backend is configured but unavailable.

## Release decision

Keep the current published standalone preview stable. The route registry test reduces structural drift in the React application, but it does not replace browser QA or backend acceptance. No production promotion or branch merge is authorized by this audit.
