# EGID V4 content reconciliation — 13 December 2026

## 1. Verified reference

- Reference repository: `ktg2f7f8f5-boop/EGID3`
- Reference branch: `codex/egid3-phase3-foundation`
- Reviewed commit: `ebf2ebfe931c823b53db01f018d81c4c9ae0f7f9`
- Main investor UI: `index.html`; the `site/index.html` copy has the same Git blob.
- The repository README identifies this as the EGID V4 investor interface plus a separate Frappe app and integration files.
- The V4 HTML is a static preview. The README and `docs/EGID-V4-STATIC-UI-INTEGRATION.md` explicitly state that GitHub Pages does not run Frappe, ERPNext, Python, workers or a database. The adapter defaults to demo mode; backend and private feature flags are opt-in.
- The repository's Releases endpoint currently returns no published GitHub releases. The Pages workflow exists, but the current live Pages deployment could not be independently confirmed during this review.

## 2. V4 content and interaction inventory

The V4 interface contains the following major content groups:

1. Authentication / guest preview, account roles, bilingual AR/EN, theme switching, responsive/mobile layout and PWA entry points.
2. Home dashboard, EGID identity, feature availability flags and the 13-stage project journey.
3. Industrial opportunities: search and filters, sale/lease, asset categories, favorites, three-item comparison, matching score, industrial-zone browsing and opportunity detail.
4. GIS/map workspace: satellite, OSM/Maps.me, Google Maps links, Plot 18 panel, distance/area measurement, CAD/DXF/GeoJSON/CSV import and a city-zone overview.
5. Project workspace: feasibility calculator, CAPEX/ROI, utility assumptions, project timeline, milestones, optional workstreams, brokerage deals and printable/exportable investor dossier.
6. Brokerage deal room: stage progression, negotiation, proposed assets, messages, documents and activity log.
7. Service hub: 13 V4 service identifiers, service matrix, requests and expert routing.
8. Seven community rooms, HR/candidate discovery and recruitment requests.
9. Procurement/product catalogue, supplier/RFQ request, international sourcing and logistics.
10. Finance and tax presentation, user finance summaries, payment/reference submission and commission calculator.
11. Licensing and authority directory, renewal/request entry points and digital delegation.
12. Official communications, templates, schedules, appointment/consultation requests and voice-note entry points.
13. B2B accommodation/hosting, business greetings, smart advisor, glossary/translation, customer support and onboarding tour.
14. Owner/admin screens for content, assets, services, sectors, feature flags, stages, deals, users, finance, bookings, journey, RBAC and audit.

This inventory records what is visibly represented in V4; it does not certify every control as a real backend workflow.

## 3. Critical evidence limits — do not copy V4 demo behavior as production data

### 3.1 Local-only behavior

V4's `saveState()` writes its state to browser `localStorage`. The room-message handler appends to local state and reports that the message was saved. The HR and products panels render local JavaScript arrays. These are demo interactions, not durable EGID records, verified candidates, supplier offers or moderated communications.

The V4 bridge documentation also states that investor portal, brokerage, professional services and owner-asset features remain disabled until their matching server workflows pass acceptance tests.

### 3.2 Plot 18 calibration is illustrative, not survey-grade

The V4 `calibrateNucaPoint()` function uses one anchor pair:
- local drawing point: `8039.02825, 3068.33875`
- WGS84 pin: `30.2045494, 31.7491197`

It then applies fixed latitude/longitude scale factors. This is not a documented CRS/datum transformation, does not establish drawing units, and is not a multi-control affine survey calibration. The V4 import helper also extracts coordinate pairs using text/regular-expression heuristics and draws them directly. Do not use its derived coordinates or polygons as verified boundaries.

EGID0's current server-side calibration path is the authoritative replacement: explicit units and source/target CRS, at least four documented survey control pairs, residual reporting, metre-based projected coordinates, WGS84 conversion, separate human boundary approval and separate publication. The map displays parcel polygons only after the review gate.

### 3.3 Static values that require current policy or evidence

Do not import V4's hard-coded commission percentages, tax/VAT assumptions, sample candidate names, sample supplier records, room messages, or approximate industrial-zone pins as approved live facts. Commission and finance rules must come from the versioned EGID policy registry; official rates and legal claims require dated authoritative review; geographic values require source provenance and verification.

## 4. Reconciliation with the current EGID0/Frappe core

| V4 content group | Current EGID0 evidence | Reconciliation decision |
|---|---|---|
| Industrial assets, opportunity details and maps | `EGID Industrial Asset`, public verified/published projection, coordinate review, CAD calibration and WGS84 polygon fields; map repair PR #85 merged | Keep Frappe as source of truth. Use V4's layout/content cues, not its one-anchor conversion. |
| Brokerage and deal room | Native EGID Brokerage Case, Mandate, Viewing, Offer, Deal, Commission and Payment Receipt DocTypes/APIs and lifecycle tests | Keep the server-side workflow and permissions; do not copy V4's local state. |
| Projects and journey | EGID Project, Milestone, Reference and Responsibility DocTypes; 13-stage lifecycle documented in EGID's master content | Continue closing evidence/history/checklist and responsibility-matrix gaps; avoid a second project store. |
| Licensing and compliance | EGID License Compliance Record and controlled transitions/assignment | Expand verified authority requirements and evidence templates; never present EGID as the issuing authority. |
| Service catalogue | Canonical catalogue has 15 service entries with Arabic and English content; all are Draft, Noindex and `قيد الإعداد`. Frappe has the Service Catalog Item DocType and human review/publication actions. | Preserve the 15 canonical entries. V4's 13 UI identifiers are a legacy presentation taxonomy, not permission to drop development, finance-readiness or legal-contract services. Seed missing records as drafts only; expose only approved, published and available entries. |
| Consultations and experts | EGID Service Request includes 60-minute consultation, transfer reference and manual payment review; expert/service workflows exist in the core | Continue availability, booking, conflict, notification, audit and UI acceptance tests. No automatic payment approval. |
| HR, community rooms, procurement/RFQ, B2B hosting | Represented in V4; no equivalent fully accepted transactional backend evidenced in the current core inventory | Treat as planned modules. Do not promote V4 sample candidates, rooms or suppliers to live records. Design DocTypes, ownership, moderation, retention and permissions before enabling. |
| Finance, commissions and tax | EGID finance-policy registry and brokerage commission/receipt workflows; ERPNext invoice integration remains fail-closed until implemented | Never copy V4 hard-coded rates or mark a reference as an ERPNext invoice. Use approved policy versions and actual ERPNext documents. |
| AI advisor and glossary/translation | EGID internal assistant/knowledge and oversight APIs exist; customer-facing agent actions are restricted | Keep AI in the internal support/review layer. Glossary and translation need a controlled content dictionary and reviewed terminology. |
| Owner/admin CMS and feature flags | EGID Frappe roles, audit, review queues, controlled content publication and admin APIs | Keep authorization on the server and preserve human approval for sensitive publication and actions. |

## 5. Immediate V4-derived content delivery

This branch adds the first safe content slice:

- Package the canonical 15-service Arabic/English catalogue with the Frappe app. The English translations remain Draft until editorial review.
- Seed only missing records, idempotently, as `Draft`, `Noindex`, and `قيد الإعداد`.
- Never overwrite an existing service record or its editorial/review/publication state during migration.
- Add a guest-readable GET API that returns only published services in an explicitly available state and a strict public field allowlist.
- Add the corresponding Frappe client method and integration tests.
- Keep all service items unpublished until a human reviewer confirms scope, availability, technical/legal review and publication metadata.

## 6. Ordered remaining content work

### P1 — complete the core V4 content paths

1. Wire the approved service catalogue to the existing services screen, with Arabic/English content and visible availability states.
2. Reconcile the V4 13-stage journey against EGID's canonical 13 stages; expose stage owner, responsibility, target date, dependencies, evidence, notes and customer-visible status.
3. Complete licensing/authority content templates and renewal requirements with official sources and review dates.
4. Complete project-linked engineering, construction, procurement, production-line, accounting/tax, HR, logistics, marketing/export and operations service request templates.
5. Complete brokerage opportunity details and the approved CAD/map flow end-to-end after post-merge CI.

### P2 — gated modules

1. HR candidate profiles and recruitment requests.
2. Supplier/product qualification and RFQ comparison.
3. Moderated business rooms with identity, membership, reporting and audit.
4. B2B accommodation/transport request workflow.
5. Official communications, approved templates, appointment reminders and voice evidence.
6. Glossary and reviewed translation dictionary.
7. Market intelligence and daily pulse with source, timestamp and confidence labels.

Each module must have a Frappe DocType/API, owner scope, role/query permissions, audit trail, lifecycle tests, UI integration and an explicit availability/publication state before its feature flag is enabled.

## 7. Fixed architecture and protected boundaries

- Frappe v16 + MariaDB remains the transactional source of truth.
- EGID3 V4 is a design/content reference; do not wholesale replace EGID0 or import its demo state.
- EGID1 remains untouched. Frozen v29 remains a reference.
- No React reintroduction or parallel database.
- PostGIS remains an optional spatial service; do not block the core workflow on it.
- No unverified coordinates, plot dimensions, legal claims, finance rates, candidate identities or supplier records are to be published.
- No production deployment is claimed by this content reconciliation.
