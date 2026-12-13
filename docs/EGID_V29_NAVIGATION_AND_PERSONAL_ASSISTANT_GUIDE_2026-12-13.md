# V29 Navigation Parity and EGID Personal Guide — 2026-12-13

## Decision

V16 remains the only production UI and Frappe v16 remains the operational source of truth. V29 is a UX reference, not a replacement application. RC7 remains the content and industrial-asset reference. No capability already accepted in V16 or RC7 may be removed as a side effect of navigation work.

## V29 interaction capabilities to preserve or adapt in V16

- Role-aware entry points and home shortcuts for investors, asset owners, service providers, engineers, accountants, supervisors, managers and administrators.
- Mobile bottom navigation, an accessible secondary drawer, and role-filtered destinations.
- A consistent back trail, browser/history-aware navigation, breadcrumbs and a clear way back to the active task.
- Project/deal context retention when moving between related pages; do not silently discard unsaved user input.
- Home dashboard, account dashboard, projects, opportunities, requests, services, licensing, consultations, workspace, communications and administration entry points.
- Search, bilingual Arabic/English labels, glossary, light/dark theme, print/export entry points and responsive layouts.
- iPhone safe-area support, dynamic viewport sizing, touch-sized controls and no horizontal overflow.
- Navigation controls must never be decorative: every visible destination must resolve to an implemented V16 route or be clearly marked unavailable/coming soon.

## Non-regression rules

1. Do not replace the V16 interface with V29, React or a static HTML demo.
2. Do not transfer V29 localStorage/sessionStorage persistence as operational persistence. Frappe records and permissions remain authoritative.
3. Do not remove V16 authentication, role permissions, request ownership, approval gates, audit trails or data-integrity protections.
4. Do not expose administration, finance review, asset approval, publication, assignment or other staff-only actions to customer roles.
5. Preserve all accepted RC7 opportunity, parcel, CAD calibration, geometry, service, stage and workflow capabilities.
6. Preserve Arabic RTL and English LTR behavior, and test both.
7. A route that is not implemented must be identified as unavailable or coming soon; do not route users to a dead end.

## Personal guide: two governed surfaces

### Customer-facing guide

The customer guide is a read-only, user-initiated navigation and knowledge feature. It is not an autonomous communications agent.

It must:
- Search the complete approved EGID section directory, service catalogue, published opportunities, project-stage templates, operating workflows and public help content.
- Explain the relationship between a customer's stated goal and the relevant EGID section/service/project stage.
- Offer clear next-step suggestions and route the customer to an existing V16 page or form.
- Explain required information and documents from approved content only.
- Distinguish published/available content from draft, pending review, paused, planned, unavailable or unverified content.
- Never expose private customer records, internal review notes, non-public offers, private prices, staff-only data or draft cost/duration assumptions.
- Never submit, approve, publish, assign, pay, negotiate, or contact a third party on the customer's behalf.
- Use the same bilingual dictionary and role-aware navigation rules as the portal.

### Internal EGID assistant

The existing staff-only GPT/Gemini assistant remains restricted to authorized EGID roles. Its knowledge must include the complete RC7 reference catalogue and V16 operating rules, but it must not independently approve, publish, assign, pay, make professional decisions or send customer communications.

The internal assistant may explain internal review workflows to authorized staff, while customer-facing guidance must use only public, published and approved projections.

## Canonical knowledge sources

- `rc7_content.py`: source of the 13 core stages, 5 optional extensions, 13 service categories and 7 operating workflows. Reference-only fields such as duration, cost and risk must not be presented as approved facts.
- Frappe DocTypes: authoritative review, mapping, publication and availability state.
- Published asset/service APIs: authoritative public opportunity and service data.
- V16 route registry: authoritative destinations. Do not invent routes from V29.
- V16 role/permission model: authoritative access control.

The assistant's knowledge must be generated from these canonical sources rather than maintained as a separate, drifting copy. Refresh or retrieve the current catalogue from Frappe when connected. If the server is unavailable, label the guide as offline/reference-only and do not claim current availability.

## Required customer search and suggestion behavior

For a query such as an industrial activity, a land/factory need, a licence, machinery, workforce, funding, logistics or export:
1. Identify the intent and relevant industrial lifecycle stage.
2. Search matching published opportunities and services first.
3. Search approved public help and published project/workflow templates.
4. If only a draft reference matches, explain that it is pending EGID review and do not present it as available.
5. Return the best matching V16 destination, why it matches, and the next information the customer should prepare.
6. If no reliable match exists, say so and direct the customer to the official EGID inquiry route.

Suggestions must be contextual, not fabricated. The guide must not imply that a supplier, expert, offer, appointment, service or route exists unless the current Frappe data confirms it.

## Acceptance tests

- All 17 current V16 route identifiers are represented in the bilingual guide map; staff-only routes are filtered from customer suggestions.
- Every route suggestion resolves to a real V16 destination or is labelled unavailable/coming soon.
- Search covers all 13 stages, 5 optional extensions, 13 service categories and 7 workflows from the canonical RC7 module.
- Search results show review/publication/availability status and never leak internal fields.
- A newly published service becomes discoverable without editing a second static knowledge list.
- A paused or unpublished service disappears from customer-available suggestions.
- Draft stage/workflow templates are clearly labelled as references, never live project state.
- Opportunity suggestions show only published assets and obey CAD calibration and boundary-verification gates.
- Customer guide works without granting access to staff-only GPT/Gemini endpoints.
- Internal GPT/Gemini remains role-restricted and receives the complete canonical RC7 content in Arabic and English.
- Back navigation, history, context retention, role filtering, language switching, theme switching, responsive behavior and safe areas pass regression tests.
- No accepted V16 or RC7 feature is removed.

## Current implementation status

The internal assistant knowledge builder is being updated to assemble RC7 stages, optional extensions, service categories and workflows from `rc7_content.py`, while excluding unapproved duration/cost/risk assumptions. V29 navigation guidance and route-specific context are being added to the bilingual knowledge pack.

The separate customer-facing read-only guide, live catalogue retrieval, route-action UI and full V29 navigation regression suite remain implementation work. This document is an acceptance contract, not a claim that those features are already complete.
