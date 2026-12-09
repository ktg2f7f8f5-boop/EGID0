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
1. Add record-level permission query conditions and document permission hooks.
2. Restrict publication transitions to the designated reviewer/operations role.
3. Enforce append-only audit writes through server-side methods and deny client-side mutation.
4. Add ownership/organization scoping and negative authorization tests.
5. Add input validation, rate limiting and operational logging for public intake.
6. Define privacy notice, retention and backup/restore procedures.

## Next engineering sequence
1. Install the app on a disposable Frappe Bench + MariaDB site.
2. Run Frappe DocType validation/migrations and automated tests.
3. Add transaction, negotiation, agreement, consultation, communication, notification and commission records.
4. Complete record ownership/organization scoping; current hooks are role-based and not yet tenant-isolated.
5. Build the React PWA theme, navigation, i18n and responsive shell.
6. Add a least-privilege API adapter and integration tests.
7. Add bilingual print/export and full admin operations.
8. Run security and iPhone/browser acceptance tests.

## Not claimed
No Frappe Bench or MariaDB server is provisioned by this GitHub branch. No installation, database migration, browser QA, production deployment or Pages preview of the Frappe backend has been performed. Existing EGID0 CI/Pages workflows are not modified and do not install this app.
