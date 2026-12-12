# EGID account role and permission presentation — 2026-12-12

## Decision

The published EGID preview exposes an Account Permissions entry in the top bar. The panel is deliberately explicit about the difference between a static GitHub Pages preview and an authenticated Frappe session.

## Live Frappe mode

When `EGID_API_BASE` is configured, the panel requests `egid_core.api.v1.bootstrap.get_context` using the same-origin Frappe session and displays:

- The authenticated account identity.
- Its actual EGID roles returned by `frappe.get_roles(user)`.
- Human-readable descriptions of EGID roles.
- Operational capabilities returned by server-side role gates.
- DocType read/create/write/delete permissions computed by `frappe.has_permission` for the current account.

The UI does not accept a browser-selected role as authorization. Every protected operation remains guarded by its Frappe API endpoint, document permissions, owner/assignment scope and workflow validations. The displayed DocType matrix is informative; stricter endpoint or record-level restrictions remain authoritative.

## Static preview mode

GitHub Pages is not connected to a Frappe session. The panel therefore displays a clear unavailable/not-connected notice and identifies any locally selected role as a preview-only simulation. It must not label that local state as an authenticated account or claim live permissions.

## Included roles

- System Manager
- EGID Client
- EGID Verification Officer
- EGID Brokerage Officer
- EGID Finance Officer
- EGID Project Manager
- EGID Consultant
- EGID Expert
- EGID Read Only Auditor
- EGID AI Operations Manager
- EGID AI Agent Supervisor

## Validation

Added backend tests for authenticated and guest bootstrap contexts, and frontend static tests that verify the permission panel consumes the Frappe context and visibly distinguishes disconnected preview mode.

## Release boundary

Code is on `EGID-UNIFIED-FRAPPE-CORE`. GitHub Actions and Pages deployment must pass before considering the latest preview updated. This does not connect the static preview to a live Frappe server and does not change EGID1 or production.
