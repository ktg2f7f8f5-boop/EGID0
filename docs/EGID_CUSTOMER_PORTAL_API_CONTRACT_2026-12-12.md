# EGID Customer Portal API Contract — 2026-12-12

## Purpose
Provide the signed-in EGID Client with a bounded view of their own service requests and projects without granting generic Desk read access to internal project records.

## Ownership
- Service requests are scoped by the server-side `requested_by = frappe.session.user` predicate.
- Projects carry a server-populated `client_user` link.
- Projects converted from a service request inherit `request.requested_by`.
- Projects converted from a completed brokerage deal inherit the deal's explicit `client` User link.
- Manually created projects remain unlinked to a portal account unless a trusted staff workflow explicitly establishes that relationship. Email/phone similarity is not identity proof.

## Access model
- `get_my_egid_portal_overview` is GET-only and requires an authenticated user with the `EGID Client` role.
- The endpoint uses fixed server-side owner filters. It accepts no user ID, project ID, owner, or arbitrary filter from the caller.
- No `EGID Client` read permission is granted on `EGID Project`; generic Desk/API document reads remain denied.
- The endpoint returns an allowlisted subset of request/project fields only.
- Milestone output excludes internal notes and responsible-user identity. Project internal notes, assignment details, comments, finance records, invoices, and payment records are not returned.
- Service request visibility remains owner-scoped by the existing request permission hooks.

## Response limits
- At most 50 service requests and 50 projects.
- At most 500 milestone rows across the returned projects.
- No attachments or private evidence URLs are returned.
- No payment confirmation or accounting balance is inferred from customer-submitted receipt evidence.

## Acceptance tests
- GET-only whitelist.
- Client role required; non-client roles and Guest denied.
- Request and project queries are filtered by the authenticated session user.
- Project document read permission is not granted to EGID Client.
- Milestone field allowlist excludes internal notes and responsible-user fields.

## Deliberate exclusions
Customer-side editing, uploads, project comments, appointment rescheduling, invoice viewing, and payment actions are not exposed by this read-only overview. Each requires a separate workflow, explicit permission model, and audit trail.
