# EGID Project Control Desk Page

## Purpose
The native Frappe Desk page `egid-project-control` gives authorized EGID staff a bounded overview of the central industrial-project lifecycle. It is a presentation layer over the existing project API and DocTypes; it does not create a second project store or bypass domain workflows.

## Navigation
- Workspace: **EGID Projects**
- Module: **EGID Projects**
- Page route: `/app/egid-project-control`
- Primary action: create a new `EGID Project`
- Workspace links retain the native DocType list and form views for projects, milestones, references, service requests, service catalog, compliance, brokerage, ERPNext invoices, payments, tasks and events.

## Data contract
The page calls only:
`egid_core.api.v1.projects.get_egid_project_overview` using GET.

The server remains authoritative for:
- authentication and role checks;
- project visibility scope;
- aggregate counts by status and lifecycle stage;
- the ten most recently modified projects;
- exclusion of private/internal notes and unrelated client data.

Brokerage and Finance Officers receive only the records assigned to their respective project domain. Project Managers, Verification Officers and System Managers receive the portfolio scope permitted by the API. The page itself does not accept filters that can widen this scope.

## Interaction and safety
- Refresh re-requests the server overview.
- New Project is shown only to System Managers, EGID Project Managers and EGID Verification Officers, matching the DocType create roles; create permission and validation remain server-side.
- Brokerage/Finance Officers and Read Only Auditors retain their permitted overview without being offered a create action.
- Project titles link to the native DocType form.
- All rendered record values are HTML-escaped.
- A failed request displays an error state and does not mutate project data.
- No client-side status transition, assignment, payment or approval is implemented here; those actions must use their dedicated POST APIs.

## Project record permissions
The project DocType uses native Frappe permission hooks in addition to the overview API:
- Brokerage Officers can read only projects assigned to their brokerage user field.
- Finance Officers can read only projects assigned to their finance user field.
- Users holding both roles receive the union of their two assignment scopes.
- These domain roles remain read-only on the central project record; project mutation stays with System Managers, Project Managers and Verification Officers according to DocType permissions.
- List queries are scoped by a server-side permission query condition, while direct document reads are checked against the same assignment fields.

This keeps the Desk dashboard, list views and direct project forms aligned; it does not expose customer records or internal notes.

## Project milestone operations
The central project API now exposes two POST-only operations:
- `add_egid_project_milestone`: adds a milestone with a validated lifecycle stage, optional target date, accountable EGID staff member and note.
- `update_egid_project_milestone`: updates the milestone status, target date, accountable staff member or note.

Milestone controls enforce:
- no additions or edits after project cancellation, completion or archival;
- no milestone stage earlier than the project's current stage, and no new milestone in the Closed stage;
- no duplicate title within the same project stage;
- active EGID operational-role assignees only;
- explicit forward status transitions, with completion date recorded by the server when marked Completed;
- no updates to a milestone outside the specified project.

These operations remain internal staff workflows. They do not create customer-visible promises or confirmed appointments.

## Compatibility
Implemented as a standard Frappe Page (JSON, JS and CSS) under `frappe_app/egid_core/page/egid_project_control/`. It uses Frappe Desk APIs and theme variables, with no React dependency and no separate database.

## Validation
The Frappe test suite checks page metadata, role allowlist, dashboard API binding, GET usage, create action and Workspace navigation. Runtime installation and migration tests must pass on the current branch before the page is considered runtime-verified.
