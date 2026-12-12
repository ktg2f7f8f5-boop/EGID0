# EGID Central Project Record — Implementation Note

**Scope:** EGID0 / EGID-UNIFIED-FRAPPE-CORE  
**Runtime target:** Frappe v16 + MariaDB  
**Status:** Implemented on the architecture branch; runtime acceptance pending.

## Purpose

`EGID Project` is the canonical lifecycle record for an industrial or commercial-industrial development engagement. It is not a replacement for the records owned by CRM, Assets, Brokerage, Services or Compliance. It connects them without duplicating their source data.

## Delivered model

- `EGID Project` stores the project identity, client contact snapshot, project type, lifecycle stage, project status, EGID project manager, target/actual dates, industrial activity, geography and estimated investment.
- `EGID Project Reference` is a controlled child table that links a project to an existing Service Request, Industrial Asset, Asset Inquiry, License Compliance Record, Brokerage Case/Mandate/Deal, CRM Lead/Deal/Organization, ERPNext Sales Invoice/Purchase Invoice/Payment Entry, Task or Event through a Dynamic Link. The controller enforces an explicit DocType allowlist, existence and uniqueness.
- `EGID Project Milestone` stores milestone title, lifecycle stage, status, responsible user, target/completion dates and notes.
- `EGID Project Responsibility` is a project child table covering EGID service areas from feasibility and licensing through engineering, construction, finance, procurement, HR, logistics, sales, operation and expansion. Each row records required/optional/deferred state, accountable party, execution status, owner, due/completion dates, estimated/approved cost, currency, evidence and notes. External providers cannot be assigned until their vetting, named identity, signed agreement and private agreement attachment are recorded.
- Project records have change tracking and staff/auditor role permissions. Brokerage and finance officers are assigned per project; their link permissions are limited to projects assigned to them. Customer-facing project access is deliberately not opened until portal ownership and row-level permission tests are implemented.

## APIs

All project mutation APIs are POST-only and staff-gated:

- `create_egid_project`
- `create_project_from_service_request` — creates the canonical project and links the originating request.
- `get_egid_project_overview` — bounded GET-only dashboard; project managers/verification roles see the portfolio, brokerage/finance officers see only their assigned projects.
- - `create_project_from_brokerage_deal` — converts a completed brokerage deal into a project and links the deal, case, mandate and industrial asset.
- `add_project_reference`
- `transition_egid_project` — enforces allowed status transitions and forward-only lifecycle progression.
- `assign_egid_project_manager`
- `assign_project_domain_owner` — assigns a project-scoped Brokerage Officer or Finance Officer before allowing that role to link its domain records.
- `add_egid_project_comment` — writes internal comments to the native Frappe project activity timeline.

When a Service Request or License Compliance Record is linked, its legacy textual `project_reference` field is synchronized to the canonical project name during this staged migration. The project reference child row remains the typed relationship record. CRM, ERPNext finance and operational documents remain owned by their respective Frappe apps.

## Lifecycle controls

- New projects start as Draft / Opportunity.
- Status changes are restricted to the transition map in the API.
- Lifecycle stage cannot move backwards through the normal transition API.
- A project cannot be marked Completed without an actual completion date.
- Cancellation and archival require a documented reason.
- Negative investment values and invalid date order are rejected.
- A project cannot link unsupported DocTypes, missing records or the same record twice.
- A completed milestone requires a completion date.

## Deliberate boundaries

- No Supabase production mutation or data cutover.
- No EGID1 or main-branch modification.
- No parallel project model in React.
- No accounting ledger in EGID; ERPNext remains the intended financial engine.
- No customer Portal visibility until owner-scoped read/list tests and browser E2E acceptance exist.
- GIS/PostGIS remains deferred.

## Acceptance still required

1. Frappe v16/MariaDB migration and test run on the current branch.
2. Negative permission tests for non-staff users, unassigned brokerage/finance users and cross-project access.
3. Transactional tests for request/deal-to-project creation and duplicate linking.
4. Full lifecycle integration test joining request, asset, compliance, service responsibility rows, milestones and brokerage deal when the deal DocType contract is verified.
5. Desk/Portal E2E, Arabic/English RTL/LTR and A4 export tests.

A committed DocType and API implementation is not equivalent to a production-ready module. Release acceptance remains gated on the checks above.


## Responsibility matrix implementation update — 2026-12-12

The project responsibility child DocType and parent table field have been added to the development branch. Basic controller validation rejects negative costs, inconsistent custom service-area labels, incomplete completion dates, and external assignments without an EGID vetting decision plus signed private agreement evidence. Dedicated tests were added to the project test suite. This is code-level implementation; Frappe v16 migration/runtime acceptance remains pending and the feature is not yet production-enabled.
