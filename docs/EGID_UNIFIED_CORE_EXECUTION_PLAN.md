# EGID Unified Core — Execution Plan

## Milestone 0 — Baseline and protection
- Preserve EGID-V3 as the visual reference.
- Keep this branch isolated: EGID-UNIFIED-FRAPPE-CORE.
- Record source commit and compare every change against the reference.
- Do not alter EGID1, main, or EGID-V3.

## Milestone 1 — Frontend experience extraction
- Inventory every route, control, role, modal, form, navigation item and state transition in the current interface.
- Capture responsive screenshots at phone, tablet and desktop breakpoints.
- Extract design tokens (dark/light), typography, RTL/LTR, safe-area behavior, motion timings and reusable components.
- Build route registry and page modules without changing the approved visual language.
- Add automated route smoke tests and interaction tests.
- Remove fake success notifications and clearly label features not yet backed by the server.
- Add optional manual location/address and Google Maps share URL to the new-opportunity form.
- Add Open Location and Copy Link actions to opportunity list/detail cards; show an explicit not-provided state.
- Keep map embeds, coordinate capture, geocoding, GIS and PostGIS out of this phase.

Acceptance: all existing visible routes render; navigation works; no dead controls; RTL/LTR and theme switching pass; no loading dead-end.

## Milestone 2 — Frappe application foundation
- Create a standalone custom Frappe app named egid_core (not a fork of Frappe).
- Pin supported Frappe major/minor version after compatibility verification.
- Add app hooks, modules, fixtures, DocType definitions and migrations.
- Start with organizations/contacts, industrial assets, asset verification, service requests, projects, experts, deal rooms and audit events.
- Configure roles: EGID Administrator, Verification Officer, Brokerage Officer, Project Manager, Consultant, Expert, Investor/Client, Read-only Auditor.
- Add permission tests for role and document ownership boundaries.

Acceptance: clean bench install, migrate, and automated tests succeed; no client-controlled role escalation.

## Milestone 3 — API and workflow integration
- Implement versioned API resources and typed frontend client.
- Map login/session/CSRF behavior to Frappe's supported session model.
- Implement server-side workflow transitions and audit events.
- Connect the frontend progressively, module by module.
- Preserve manual review gates for asset verification, publication and payment confirmation.

Acceptance: API contract tests and end-to-end journeys pass; no authoritative records depend on browser storage.

## Milestone 4 — Complete business journeys
1. Client registration and organization profile.
2. Industrial asset submission by authorized channel.
3. EGID verification and controlled publication.
4. Opportunity inquiry and brokerage mandate.
   - Opportunity submitter may type a location/address and optionally paste a Google Maps share URL.
   - Server validates HTTPS Google Maps hosts; reviewer-controlled publication remains mandatory.
5. Visit scheduling and documented inspection.
6. Offer, negotiation and deal room.
7. Commission calculation and review.
8. Project setup, stages, service requests and expert assignments.
9. Consultation booking and manual payment-reference review.
10. Reports, notifications and audit.

Acceptance: each journey has defined states, ownership, permissions, failure handling and audit evidence.

## Milestone 5 — Quality, security and release
- Unit, integration, browser, accessibility and responsive tests.
- Arabic/English content and layout review.
- Security review of sessions, CSRF, permissions, files, exports and logs.
- Performance review and backup/restore drill.
- Staging deployment only after explicit environment setup.
- Production release only after user acceptance and independent review.

## Immediate implementation sequence
1. Add the Frappe app scaffold in this branch.
2. Extract the design system and navigation shell.
3. Define DocTypes and permission matrix.
4. Implement API contract and connect one vertical slice (asset inquiry → verification → publication).
5. Expand remaining modules using the same tested pattern.
