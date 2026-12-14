# RC7 → Frappe V16 Content Parity Register

**Date:** 2026-12-13  
**Implementation branch:** `feat/v16-rc7-content-parity-2026-12-13`  
**Base:** PR #87 head `92dcc4de5c529ba470b5c238bf54f599fbfada31`  
**Reference:** User-supplied standalone RC7 HTML (828,673 bytes; SHA-256 `0c935cb5b8115e4c0b08ebce74be15c9051684a5eb00598ee6dd5054e42654ee`).

## Architecture decision

- V16 remains the only target UI and application version.
- Frappe v16 remains the source of truth for persistence, permissions, workflows, review, publication and audit.
- RC7 is the content, journey, navigation and industrial-detail reference. It is not a replacement application.
- V29 remains the navigation/interaction reference; RC7 remains the industrial content and property-detail reference.
- No React replacement, localStorage persistence migration, or edits to EGID1.
- RC7 data that represents example people, prices, supplier offers, room messages, appointments, market rates or local finance records is not production data and must not be imported as such.

## RC7 source inventory

The standalone HTML contains nine main screens:

1. Home
2. Projects
3. Market / industrial opportunities
4. Deal room
5. Services and specialist rooms
6. Licenses
7. Account / settings
8. New request wizard
9. Full opportunity detail

It also contains the following structured content:

| Content group | RC7 quantity | Source content |
|---|---:|---|
| Main project stages | 13 | Stage title, description, owner, authority reference, duration/cost reference, risk, documents, tasks, completion gate and source reference |
| Optional project extensions | 5 | Additional equipment, raw materials, technical workforce, logistics/export, ISO/clean energy |
| Service categories | 13 | Arabic/English titles and descriptions, stage/category references |
| Operating workflows | 7 | Brokerage, consulting, expert, supplier, B2B company, contracting/site services, incorporation/licensing |
| Specialist rooms | 7 | Sector room concepts; member names and sample messages are demo data |
| HR expert examples | 4 | Example profiles only; not verified people or live availability |
| Supplier/product examples | 4 | Example product/vendor cards only; not approved supply offers |
| Document templates | 4 | Client brief, brokerage mandate, operating-license checklist, feasibility summary |
| Schedule examples | 3 | Demo appointments only |
| Glossary | Versioned dictionary | Industrial, legal, engineering and brokerage terms |
| Role workspaces | Multiple roles | Investor, asset owner, expert, broker, accountant, engineer, contractor, supervisor, departments, admin |
| Opportunity comparison | Up to 3 assets | Property matching and side-by-side comparison |
| Property detail | Plot 18 and sample assets | P1–P4, adjacent plots, side dimensions, recorded area, coordinates, Plus Code, map links and calibration panel |

## V16 implementation inventory

Verified in the V16 Frappe branch before this change:

| Frappe area | Existing implementation |
|---|---|
| Customer portal | Owner-scoped project/request summary and industrial reference map |
| Industrial assets | `EGID Industrial Asset`, public verified/published projection, inquiry flow, coordinate/license review |
| CAD/GIS | Server-side affine calibration, explicit units and CRS, residuals, projected measurements, WGS84 vertices, separate boundary approval |
| Projects | `EGID Project`, 14 canonical lifecycle stages, milestones, references, responsibilities, role-scoped overview |
| Services | `EGID Service Catalog Item`, Arabic/English descriptions, review/publication and availability state |
| Requests | `EGID Service Request`, consent, contact windows/channels, consultations and manual payment review |
| Licensing | `EGID License Compliance Record` with responsibility, authority, status, dates, cost evidence and documents |
| Brokerage | Brokerage case, mandate, viewing, offer, deal, commission and payment receipt workflows |
| Assistant | Internal staff/reviewer-only assistant using curated EGID knowledge; no customer autonomous action |
| Permissions | Frappe roles, server checks, owner-scoped records and audit comments |

A DocType/API being present does not mean its full RC7 user experience or content has been delivered.

## Parity gaps

### P0 — Customer-facing opportunity and asset content

**RC7 reference:** opportunity cards, filters, map, compare up to three assets, full detail page, dimensions, facilities, legal status, documents and map links.

**V16 gap before this branch:** the native customer portal did not provide an opportunity catalogue or complete service catalogue surface; it primarily showed customer-owned projects/requests and map pins.

**This branch adds:**
- Frappe-backed published opportunity cards using `assets.list_published`.
- Detail disclosure for published asset fields.
- Map reference link display.
- Explicit statement that only published records are shown.
- Boundary approval status display; no unapproved geometry is exposed.

**Still required:** richer filtering, three-asset comparison, full detail route, complete evidence/document panel, Apple/OSM links in the portal card where available, and polygon map rendering in the portal map. The separate V16 opportunity/GIS implementation remains the authoritative geometry path.

### P0 — RC7 content templates

**This branch adds:**
- Versioned RC7 content reference module with 13 main stages.
- Five optional extensions.
- Thirteen bilingual service category drafts.
- Seven operating workflow templates.
- Guest-safe reference API with explicit draft/review status.
- Internal-only visibility of legacy duration/cost/risk references.
- System Manager-only idempotent import of missing service records as Draft / Noindex / `قيد الإعداد`.

**Still required:** EGID review and approval of every stage, document checklist, authority reference, service scope, deliverable, limitation, owner, duration and cost before operational publication. Importing the 13 service drafts does not approve or publish them.

### P1 — Project journey parity

RC7's 13-stage journey is not identical to V16's canonical 14-stage enum. Do not replace the V16 enum or create duplicate project states. Map RC7 stage templates to V16 project stages and milestones; preserve the difference between:
- a lifecycle stage (Frappe project state),
- a stage template (content and checklist),
- a milestone/task (work item),
- an external authority decision (evidence record).

Required next: add a reviewed stage-template DocType or equivalent versioned Frappe-managed content, map templates to canonical V16 stages, and generate project milestones only after a project manager confirms the template.

### P1 — Services and specialist rooms

V16 has a service catalogue and request records, but the complete RC7 service experience is not yet present.

Required next:
- Import and review 13 service categories as Draft records.
- Add service detail, deliverables, limitations, required inputs, responsibility and availability.
- Connect service requests to project, stage, asset and responsible department.
- Add expert/provider application and human verification workflow.
- Add supplier RFQ, specification, quantity, quotation comparison and approval records.
- Add HR requirement requests and vetted expert/provider profiles.
- Decide whether specialist rooms are needed. RC7's room names may inform categories, but its members/messages must never be imported. Any future communication must be official, moderated and auditable.

### P1 — Brokerage and deal room

Frappe has the core brokerage case/mandate/viewing/offer/deal lifecycle. The missing parity is primarily the customer/staff-facing room:
- deal summary and linked asset/project,
- next action and required evidence,
- official messages and attachments,
- viewing schedule,
- offer and negotiation history,
- mandate/agreement status,
- commission/receipt state,
- controlled project handoff after deal completion.

No local demo negotiation state is to be migrated.

### P1 — License and compliance content

V16 has a compliance record and transitions. RC7 supplies useful checklist structure, but its legal durations, fees, statutory interpretations and authority sequence are not accepted as current law.

Required next:
- Build versioned checklists by license type, activity and authority.
- Include issuing authority, jurisdiction, required evidence, submission reference, expiry and renewal reminders.
- Link each checklist item to `EGID License Compliance Record`.
- Require legal/technical review before customer publication.
- Keep external authority status separate from EGID internal status.

### P2 — Templates, glossary, language and communications

RC7 includes a glossary, document templates, translation options and communication surfaces.

Required next:
- Move glossary into a versioned bilingual Frappe dictionary.
- Add document-template metadata and controlled generation/storage.
- Expand language coverage beyond the current Arabic/English portal only after translation review (French, German and Turkish are in RC7; other languages require an approved glossary).
- Consolidate official communications, appointments and request updates into a Frappe-backed inbox/calendar.
- Maintain the rule that AI supports staff/reviewers only and does not independently reply to customers or approve actions.

### P2 — Administration, reports and market intelligence

RC7's local admin, local finance journal, telemetry, market pulse and sample prices are not production-grade sources.

V16 should use:
- ERPNext accounting records for invoices, payments and ledger evidence.
- Frappe audit trails for approvals and assignments.
- Live, licensed data providers for FX/commodities/market indicators.
- Explicit data timestamps, source, verification status and stale/unavailable states.
- Server-side report generation and role-scoped exports.

## RC7 content explicitly excluded from production import

- Four sample HR profiles and their availability.
- Four sample supplier/product offers, prices, MOQ and warranty claims.
- Seven room member lists and all sample chat messages.
- Three sample appointments and dates.
- Hard-coded exchange rate, steel price, sector demand and city-growth indicators.
- LocalStorage user accounts, roles, finance journal, booking state, visitor telemetry and demo records.
- Browser-only encryption vault as a substitute for Frappe server-side security.
- Approximate single-anchor coordinate converter or client-side CAD transformation.

## Plot 18 safeguards

- Preserve the AST-18 record as a private, unpublished reference draft until source evidence is reviewed.
- The map pin is a location reference, not a surveyed centroid or parcel boundary.
- P1–P4 drawing coordinates remain unverified until source CRS, datum, axis order, units and survey control relationship are documented.
- No public polygon unless CAD calibration is Approved AND boundary review is Verified.
- No public claim of approved area or side lengths from the RC7 browser sketch.
- Use the V16 server-side multi-control-point calibration and residual reporting.
- Keep Google, Apple and OSM links as navigation references, not survey evidence.

## Acceptance criteria

1. The customer portal loads only from Frappe server APIs; no localStorage persistence or demo user state.
2. Public opportunities come only from verified and published Frappe assets.
3. Public services come only from published Frappe service records.
4. RC7 reference content is visibly marked as pending review until formally adopted.
5. The 13 stage, 5 optional-stage, 13 service-category and 7 workflow counts are covered by tests.
6. Service import is idempotent and creates only Draft / Noindex / `قيد الإعداد` records.
7. No import action can approve or publish service content.
8. Project lifecycle enum remains the V16 canonical enum; stage templates are mapped rather than duplicated.
9. No sample people, offers, messages, appointments, prices or local finance records are migrated.
10. Plot 18 public boundary display remains gated by both calibration and boundary approval.
11. Static tests and Frappe v16 runtime tests pass before merge.
12. Deployment is separate; no production or EGID1 changes are part of this branch.


## First implementation slice delivered on the branch

- `api/v1/rc7_content.py`: versioned reference definitions for the 13 + 5 + 13 + 7 RC7 content groups.
- `api/v1/rc7_catalog.py`: safe reference projection, published-and-available service projection, and privileged draft-only import.
- `public/js/egid-portal-rc7-catalog.js` and matching CSS: additive native portal sections for published opportunities, available services and the reference journey.
- `tests/test_egid_rc7_catalog.py` and `tests/egid-rc7-content-parity.test.mjs`: runtime and static contracts.
- This is an initial content/portal parity slice, not completion of every RC7 screen. Remaining modules are listed above and stay open until separately implemented and tested.


## Frappe-managed template records added

The first implementation slice now persists the stage/workflow templates in native Frappe DocTypes as well as retaining the versioned source definitions:

- `EGID Project Stage Template`: 13 main stages + 5 optional extensions, source documents/tasks JSON, completion gate, proposed V16 lifecycle mapping and a separate mapping-review state. RC7 duration/cost/risk/source fields are permission level 1 and explicitly non-operational.
- `EGID Operating Workflow Template`: seven workflow templates with participants, scope and ordered steps.
- Both DocTypes are linked from the native EGID Projects Desk workspace.
- `seed_rc7_project_templates` is System Manager-only and idempotently creates Draft / Noindex / Pending Review records.
- `approve_rc7_stage_mapping` is a separate System Manager gate; it does not change any project record or canonical lifecycle state.
- `review_rc7_reference_template` and `publish_rc7_reference_template` separate content review from publication. A stage template cannot publish until its V16 mapping is approved.
- Public template projections include only Published + Approved workflow templates and Published + Approved + mapping-approved main stages.

Optional stage templates are stored as draft extensions and are not added to the canonical project-stage enum. The canonical V16 project state machine remains unchanged.
