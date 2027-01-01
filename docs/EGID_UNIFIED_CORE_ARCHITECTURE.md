# EGID Unified Core — Architecture Baseline

> **Superseded. Kept as history only, do not build from this page.** (1 January 2027, by decision of the owner)
>
> What counts now, in this order:
>
> 1. [`AGENTS.md`](../AGENTS.md): the rules of this repository.
> 2. The plan for Frappe v16: [ADR-002](ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md) and [the completion plan](EGID_FRAPPE_COMPLETION_MASTER_PLAN_AND_AI_REVIEW_GATES_2026-12-12.md). Frappe Framework v16, ERPNext, Frappe CRM and MariaDB under `egid_core`. No React, no separate single-page application, no Supabase.
> 3. Three gates, and no other number of them:
>    - **Visitors, clients and users:** the visitor, the investor, the client, the owner of an asset, the broker.
>    - **Experts, partners and operations:** experts, consultants, engineers, contractors, suppliers, service providers, accountants, lawyers, supervisors, operations staff, and AI agents under human supervision with limited rights.
>    - **The owner and top management:** governance, policies, rights, approvals, reports, risks, and the separation of financial and administrative duties.
>
> A document that names four or five gates is history. Where this page asks for a frontend outside Frappe, it no longer holds.

## Decision
This branch is the isolated integration line for combining the approved EGID-V3 experience with an independent Frappe Framework application layer. It does not modify EGID1, main, EGID-V3, or any production deployment.

## Product principles
- Preserve the EGID-V3 visual identity, responsive shell, navigation model, motion language, Arabic-first RTL and English LTR, and dark/light themes.
- Keep the frontend independent from Frappe templates and Desk UI.
- Frappe is the authoritative application backend: identity, authorization, business records, workflow state, audit trail, notifications, files and reports.
- MariaDB is the initial transactional database. GIS/PostGIS is explicitly out of scope for this phase.
- Do not represent browser localStorage as authoritative persistence or authentication.
- Do not expose secrets, privileged roles, or owner credentials in browser code.
- No public self-service industrial listings: EGID controls verification and publication.

## Target topology
1. EGID Experience: the existing EGID-V3 interface, progressively separated into reusable components and page modules.
2. Integration/API layer: versioned /api/method/egid_core.api.v1.* endpoints; common response envelope; server-side validation; rate limits and permission checks.
3. Frappe Framework + custom app egid_core: DocTypes, roles, workflows, background jobs, notifications, audit events and reports.
4. MariaDB and private file storage, with backup/restore and retention policies.

## Frontend migration rules
- First preserve the current HTML prototype as a visual reference and regression baseline.
- Extract design tokens, typography, shell, navigation, cards, forms, sheets/modals, tables, status chips, transitions and responsive behavior into a maintainable frontend.
- Replace inline event delegation incrementally with typed page modules and a central route/navigation registry.
- Introduce an API client with timeout, cancellation, structured errors, CSRF/session handling and schema validation.
- Local storage may hold non-sensitive UI preferences and disposable demo fixtures only. Never store credentials, access tokens, authoritative business records or privileged role claims.
- Every visible action must be mapped to a real workflow action or explicitly labelled as prototype/unavailable.

## Initial domain modules
- Party / Contact / Organization
- Industrial Asset (land, factory, warehouse)
- Asset Verification and Publication Review
- Opportunity and Brokerage Mandate
- Deal Room, Offer, Negotiation and Commission
- Project and Project Stage
- Service Catalogue and Service Request
- Expert Profile, Vetting and Assignment
- Consultation and Appointment
- Document / Attachment metadata
- Invoice Reference and Payment Review (manual confirmation; no payment gateway assumed)
- Notification and Audit Event

## Security model
- Frappe roles and DocType permissions are authoritative; client-side role switching is demo-only and must be removed from authenticated mode.
- Use least privilege, owner-scoped permissions, server-side validation and explicit workflow transitions.
- Keep private documents in private storage and serve only after permission checks.
- Audit sensitive actions: verification, publication, assignment, offer, negotiation, commission, payment review, permission changes and exports.
- Never ship API keys, owner PIN hashes, service credentials or secrets in frontend assets.
- Use synthetic demo data separated from operational data.

## API conventions
- Namespace: /api/method/egid_core.api.v1.<resource>.<action>
- Read operations return paginated records and explicit verification status.
- Writes require authenticated session, CSRF protection, permission checks, input validation and idempotency where applicable.
- Common error envelope: { "ok": false, "code": "FORBIDDEN", "message": "..." }.
- Never return unverified values as confirmed. Use explicit states: draft, pending_review, verified, published, rejected, paused, archived.

## Delivery gates
1. Repository and branch isolation verified.
2. Frappe custom app scaffold imports and installs on a clean supported bench.
3. Domain DocTypes and role/permission tests pass.
4. API contract and integration tests pass.
5. Frontend visual regression and navigation tests pass.
6. End-to-end user journeys pass with synthetic data.
7. Security review, backup/restore test and operational handover pass.
8. Only then consider deployment or production data migration.

## Non-goals for this branch's first milestone
- No production credentials or external hosting/domain connection.
- No PostGIS/GIS dependency.
- No payment gateway or automated bank settlement.
- No uncontrolled uploads or automatic publication.
- No changes to EGID1 or the currently published EGID-V3 branch.
