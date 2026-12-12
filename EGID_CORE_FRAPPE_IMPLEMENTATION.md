# EGID Core on Frappe — Implementation Track

**Branch:** `codex/egid-core-frappe-mariadb`  
**Status:** Foundation scaffold committed; not yet installed or runtime-tested.

## Why this branch exists
This is an isolated implementation experiment within EGID0. It does not replace the current React/Vite + Supabase application, alter the default branch, or touch EGID1. Keep all Frappe work under `frappe_app/` until a reviewed migration strategy exists.

## Accepted architecture
- Backend application: Frappe Framework custom app `egid_core`.
- Database: MariaDB managed by Frappe.
- Frontend: retain React + TypeScript + Vite as the independent PWA; connect to Frappe through a separately designed authenticated API adapter.
- UX: hybrid, iPhone-first, complete portals, Arabic/English RTL/LTR, dark/light themes.
- No GIS/PostGIS in phase one.
- No open marketplace: EGID verifies property records and approves publication.
- Demo fixtures must be synthetic and segregated from production.

## Included in this foundation
- Visitor UX and navigation specification with public/customer/operations information architecture, lifecycle journeys, quality budgets and acceptance matrix (`docs/EGID_VISITOR_UX_NAVIGATION_SPEC.md`).
- Device-local navigation preferences in the React UI foundation: compact density, visible labels, safe last-page restore, reduced motion and restore defaults.
- Safe visitor last-section persistence restricted to public preview sections.
- Accessible labels/tooltips on desktop and iPhone primary navigation controls.
- iPhone floating UI tools repositioned above the fixed tab bar to prevent overlap.
- Packaged Frappe app skeleton.
- Initial roles created without granting System Manager.
- Industrial Property DocType with EGID verification gate before publication.
- Service Request DocType with lifecycle, responsibility selector and closure validation.
- Audit Event DocType restricted to trusted server-side inserts and read-only access.
- Server-side record permission hooks for properties, service requests, audit events and industrial projects.
- Industrial Project DocType with lifecycle, budget and operational-date guards.
- Organization and Investor Profile records with identity and investment-range validation.
- Expert Provider records with EGID approval gates.
- Project Phase and Project Task records with progress, schedule and closure guards.
- Role-based record-level hooks for the new organization, investor, provider and delivery records.
- Additional regression tests for profile and project delivery rules.
- Regression tests for role access, audit insertion and project lifecycle validation.
- Separate implementation documentation.

## Important security limitations
The current DocType role permissions are a starting point, not a complete production authorization design. Before real data:
1. Complete ownership/organization scoping; current rules are role-based and do not yet isolate each client's records.
2. Add negative authorization tests against a live Frappe site and verify all REST endpoints.
3. Add rate limiting and operational logging for public intake.
4. Define privacy notice, retention and backup/restore procedures.
5. Review append-only audit behavior and privileged System Manager exceptions before production.

## Next engineering sequence
1. Finish the React visitor shell and navigation behavior; verify the existing landing, guest preview and conversion-to-auth journeys.
2. Run static/build checks and browser QA at iPhone, tablet and desktop breakpoints; fix accessibility and safe-area defects.
3. Add transaction, negotiation, agreement, consultation, communication, notification, service catalog and commission records.
4. Complete record ownership/organization scoping; current hooks are role-based and not yet tenant-isolated.
5. Provision a disposable Frappe Bench + MariaDB site; install the app and validate DocTypes/migrations.
6. Add a least-privilege typed React API adapter and integration tests; do not call arbitrary DocType endpoints from UI.
7. Add bilingual print/export and full admin operations.
8. Run security, accessibility, performance and iPhone/browser acceptance tests before considering release.

## Not claimed
No Frappe Bench or MariaDB server is provisioned by this GitHub branch. No installation, database migration, browser QA, production deployment or Pages preview of the Frappe backend has been performed. Existing EGID0 CI/Pages workflows are not modified and do not install this app.
