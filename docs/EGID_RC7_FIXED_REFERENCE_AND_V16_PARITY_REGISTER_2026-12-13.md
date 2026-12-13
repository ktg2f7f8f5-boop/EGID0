# EGID RC7 Fixed Reference & Frappe v16 Parity Register

**Date:** 2026-12-13  
**Canonical repository:** `ktg2f7f8f5-boop/EGID0`  
**Working branch:** `fix/v16-opportunity-map-links-reference-2026-12-13`  
**Architecture:** Frappe Framework v16 + Frappe CRM v16 + ERPNext v16; native Frappe Web Portal/Desk.  
**Purpose:** Preserve the uploaded EGID Beta RC7 HTML as a fixed content and interaction reference while bringing the existing V16 implementation to functional parity. This document is a specification and gap register, not a claim that every item is implemented or deployed.

## 1. Immutable source references

The following uploaded artifacts are the reference baseline for this work:

- `EGID_Beta_RC7___Frappe_Ecosystem___بوابة_مصر_للتنمية_الصناعية___النسخة_التجريبية_المعتمدة.html`
  - SHA-256: `0c935cb5b8115e4c0b08ebce74be15c9051684a5eb00598ee6dd5054e42654ee`
  - 828,673 bytes; standalone HTML; 9 primary page containers.
- `EGID_Beta_RC7_Frappe_Deploy_Package.zip`
  - SHA-256: `3b93e3444527aef460a30459ec6e0d1904fb09041178ed667d6977d2ced8472f`
  - 52 archive entries; contains a legacy RC6 standalone shell and a small Frappe app scaffold.

The source HTML and ZIP are reference artifacts. Do not overwrite them, rename them as V16, or deploy them as the production UI. The ZIP's README describes RC6 and its Frappe install guide says v15+, so it is not the authoritative V16 implementation package.

## 2. Non-negotiable implementation rules

1. V16 remains the only target UI and Frappe v16 remains the system of record.
2. RC7 is a fixed reference for content, terminology, visual hierarchy, map controls, calibration presentation, plot diagrams, and workflow coverage—not a replacement application.
3. Do not introduce React, a parallel browser-side asset database, Supabase browser writes, or a second source of truth.
4. Keep EGID1, production data, and the frozen v29 reference untouched.
5. Keep GIS/PostGIS integration staged. Core V16 delivery must not wait for owner-level PostGIS security remediation.
6. Preserve all source evidence, CRS declarations, CAD units, review states, and audit history. Never silently infer a CRS or convert a map pin into a survey control point.
7. Never present unverified sample or demo coordinates as live industrial assets.
8. No parcel polygon is publicly displayed as verified until CAD calibration is approved and the parcel boundary is independently verified by an authorized reviewer.
9. Do not publish an asset until the EGID verification/publication gates pass. Asset approval lifecycle and project lifecycle are separate: RC7 has 13 project stages and separately describes a 14-stage asset approval cycle.
10. Any content not yet implemented must be visibly labelled as unavailable, pending, under review, or coming soon—not silently omitted or falsely shown as complete.

## 3. RC7 reference inventory

### 3.1 Primary navigation and platform surfaces

The RC7 HTML contains these principal page containers:

- Home / dashboard
- Projects
- Market / industrial opportunities
- Deal / brokerage journey
- Services
- Licenses and compliance
- Account
- Request
- Full-screen detail page

Additional cross-cutting surfaces include owner/admin controls, global search, notifications, role-aware routes, bilingual dictionaries/glossary, PWA install support, print/export, support/contact, and internal review surfaces.

### 3.2 Industrial opportunities and asset cards

The V16 opportunity catalogue and every opportunity detail view should support, where source evidence exists:

- Arabic/English title and description
- Asset type and transaction type (sale, lease, investment)
- Governorate, city, industrial zone, block and plot hierarchy
- Land area and built-up area as separate values
- Asking price and currency, with undisclosed values supported
- Structure type (open land, steel hangar, concrete building)
- Utilities: electrical load, water, industrial drainage, gas where verified
- Civil defence / safety status
- License status and expiry only after review
- Location address and external map references
- Coordinate source and coordinate review status
- CAD source file, source CRS, drawing units, control points, calibration results and boundary review status
- Documents/evidence, reviewer notes (internal only), publication status and last update
- Clear CTAs: open map, view full details, request information/inspection, and start brokerage workflow where authorized

Filtering and comparison should cover city/zone, area range, power, price, structure, utilities/safety and license status. Do not expose internal review notes or owner contact data in public projections.

### 3.3 Maps and map presentation

The RC7 map reference includes:

- Satellite imagery and street/OSM-style basemap switching
- Interactive Egypt industrial-zone overview
- 10th of Ramadan reference sector view
- Plot 18 CAD/survey drawing panel
- Asset markers and map-to-opportunity navigation
- Google Maps and Apple Maps reference links
- Measurement tool for line distance and polygon area
- Imported geometry/coordinate preview
- Responsive mobile/tablet/desktop layout, scale/zoom and explicit loading/error/empty states

V16 must use Leaflet map presentation already present in the repository and load only Frappe-approved records. Map layers and map pins are navigation aids; external map pins are not parcel boundaries or survey control points.

### 3.4 Plot 18 reference drawing and survey evidence

The RC7 diagram provides the intended presentation pattern: four labelled vertices P1–P4, plot number, neighboring plots, side labels, side lengths, registered area, plus code, coordinate table and a CAD calibration panel.

The HTML labels Plot 18 as East Al-Robiki (industrial developer area), registered area 2,180.95 m², plus code 6P3X+RJ9 and reference centre 30.2045494, 31.7491197. It lists these source pairs:

| Point | Local E | Local N | WGS84 latitude | WGS84 longitude |
|---|---:|---:|---:|---:|
| P1 | 8007.104 | 3081.595 | 30.2046690 | 31.7487879 |
| P2 | 8041.712 | 3033.151 | 30.2042320 | 31.7491476 |
| P3 | 8071.001 | 3054.801 | 30.2044273 | 31.7494520 |
| P4 | 8036.296 | 3103.808 | 30.2048694 | 31.7490913 |

RC7 labels the sides as North 36.67 m (Plot 17), South 36.24 m (Plot 19), East 59.48 m (utilities corridor then street), and West 59.57 m (utilities easement). These are source assertions to display with provenance and review status; they are not automatically a certified geometry.

**Important technical qualification:** RC7's browser function `calibrateNucaPoint()` converts one E/N point using a fixed local approximation anchored to one Google pin. That is not a defensible CAD georeferencing solution. Its text importer also uses heuristic number-pair extraction and does not reliably preserve GeoJSON geometry/CRS. Do not port these algorithms. Reuse the visual layout only; use the V16 server-side multi-control-point affine calibration, CRS/unit validation, residual reporting and reviewer approval workflow.

### 3.5 Project lifecycle

RC7 contains 13 sequential project stages:

1. Idea, industrial city and preliminary land selection
2. Legal entity/company incorporation (GAFI)
3. Opportunity and land/factory allocation (IDA)
4. Detailed feasibility and engineering design
5. Building permit and preliminary approvals
6. Contracting, construction, environment and civil defence
7. Equipment import/supply and temporary industrial register
8. Industrial operating license
9. Permanent industrial register and Federation of Industries
10. Workforce, HR and pilot operations
11. Full production, quality/ISO and supply chain
12. Marketing, sales, contract manufacturing and export
13. Expansion, additional production lines and sustainable development

Five optional workstreams are listed separately: additional machinery, raw-material supply, workforce training, logistics/export, and international certification/clean energy.

Each stage should carry owner, responsible party, authority, target duration, cost estimate, risk, required documents, tasks, confirmation gate, status, due date and completion evidence. Investor view may be simplified, but internal teams need the complete controlled lifecycle. Do not confuse these 13 project stages with the separate 14-stage asset verification/publication process.

### 3.6 Service catalogue

RC7 contains 13 service families:

1. Government licenses and approvals
2. Marketing and sales
3. Human resources
4. Legal services
5. Accounting, tax and finance
6. Procurement and supplies
7. Construction and contracting
8. Engineering and design
9. Transport and logistics
10. Intermediate industries and contract manufacturing
11. Consulting and feasibility studies
12. Translation and foreign-investor services
13. Housing and support services

Each service should have category, bilingual title/description, eligibility, request form, responsible party, required/optional status, service status, expected duration, indicative cost/quote policy, documents, linked project/asset, assigned provider and approval/follow-up status. External providers must be vetted and EGID-controlled; this is not an open self-service marketplace.

### 3.7 Seven operating workflows

RC7 describes seven linked workflows:

1. Industrial real-estate brokerage
2. Consulting
3. Expert onboarding and engagement
4. Supplier (raw materials and equipment)
5. Corporate B2B
6. Contracting and services
7. Company incorporation, licenses and consulting

Each workflow must map to Frappe DocTypes, workflow states, role permissions, assignment, documents, official communications, review gates, and an auditable timeline. A visual stepper without persisted workflow state is not completion.

### 3.8 Other content families to preserve

- Feasibility calculator: CAPEX, ROI, estimated timeline and project start
- Engineering utilities/load calculator: buildable area, setbacks, electricity, water and drainage
- Economic comparison: buy/build vs lease vs contract manufacturing
- Licensing and compliance tracking
- Brokerage mandates, inspections/viewings, offer versions, negotiation, deal, commission and receipts
- Consultation requests and appointment scheduling
- Expert applications and vetting
- Procurement/supply quote requests
- International investor packages and translation
- Corporate accommodation/hospitality and transfers
- Business community and seven industrial rooms
- Finance ledger, fee entries, VAT display, receipts and CSV export
- Market intelligence dashboards and sector/city demand indicators
- Official greetings/occasions
- Notifications, official customer communication, voice-note evidence and appointment history
- A4 bilingual print/PDF and spreadsheet export
- Arabic/English RTL/LTR, terminology dictionary and responsive dark/light presentation
- Admin/owner CMS, review queues, provisional supervisor/manager actions and final owner approval

A listed UI label or static mockup is not evidence of a functioning backend workflow. Each family must be mapped to its authoritative Frappe records and acceptance tests.

## 4. Current V16 implementation evidence and gaps

The current branch already has a stronger and safer foundation than the RC7 prototype for geospatial review:

- `EGID Industrial Asset` DocType includes source CAD attachment, raw vertices, source CRS and units, target projected CRS, survey control points, affine parameters, calibration state, residuals, measured area/perimeter, transformed vertices, WGS84 map vertices and boundary review state.
- Server-side `cad.py` implements 2D affine least-squares fitting with multiple control points, rejects insufficient/collinear control sets, calculates per-point residuals/RMS/max residual and transforms parcel vertices.
- `assets.py` exposes controlled CAD calibration/review methods and filters public geometry until both calibration and boundary review are approved.
- `frontend/egid-map-polish.js` loads the published Frappe asset projection and draws only approved WGS84 polygons; map popups use safe DOM text.
- The native Frappe customer portal contains a responsive Leaflet map with satellite/street layers and explicit empty/error states.
- The AST-18 draft path is intentionally private and unpublished; its reference pin is not a cadastral centroid or survey control.

### Confirmed gaps to close

1. **Opportunity-list map affordance:** every opportunity card needs a reliable route to its location/map, not just a map on the portal home or a separate GIS page.
2. **Opportunity detail survey panel:** the full detail page needs the RC7-style plot sketch, P1–P4 table, side labels, area/perimeter, source/CRS/units, control-point residuals and review-state badges, with values bound to the same Frappe asset record.
3. **Map/detail synchronization:** selecting a marker must open the corresponding opportunity detail; opening a detail must focus the same record on the map; filters and map layers must remain coherent.
4. **Apple Maps reference:** preserve it as a restricted reference URL alongside Google Maps; it must not be used as a georeferencing control point.
5. **Calibration user interface:** the server calculation and reviewer gates need a usable staff form for uploading controlled CAD evidence, declaring CRS/units, entering at least four well-distributed control pairs, previewing residuals and submitting for review.
6. **Geometry import QA:** DXF/CSV/GeoJSON import needs format-aware parsing, file size/type controls, CRS declaration and staging. Do not rely on heuristic coordinate regexes or browser-side auto-publication.
7. **Map measurement:** retain an explicitly approximate user measurement tool for exploratory measurement, separate from certified CAD area/perimeter.
8. **Asset schema parity:** verify and add missing structured commercial/physical fields where absent: separate land/built area, asking price/currency, structure type, utilities, safety/civil defence, license state/expiry, source identifiers, document evidence and bilingual content.
9. **Asset/plot drawing labels:** generate dimension labels and polygon outlines from approved geometry. Do not hardcode Plot 18 dimensions into a generic component or draw a stylized diagram that implies engineering accuracy.
10. **Project stage parity:** persist all 13 RC7 stages and their evidence/owners/gates in Frappe; distinguish customer-facing subset from internal full workflow.
11. **Service catalogue parity:** reconcile the 13 RC7 service families against Frappe Service Catalog DocTypes and prove request submission, assignment, review and completion.
12. **Seven workflow parity:** map each workflow end-to-end and identify which are implemented, partial, scaffolding or missing.
13. **Supporting modules:** feasibility, engineering calculator, economic comparison, expert vetting, procurement, international services, corporate accommodation, business rooms, finance/receipts, market intelligence, greetings, print/export and bilingual glossary need per-module status and end-to-end tests.
14. **Role and publication controls:** client, owner, supervisor, manager, engineer, accountant, contractor and administrator views must be enforced server-side; UI hiding is not authorization.
15. **Demo/live distinction:** static reference data and synthetic test records must be visibly identified and never leak into the live published-asset projection.

## 5. Required implementation sequence

### M1 — Opportunity + GIS parity
- Finish PR #87 and retain its passing static and Frappe v16 runtime checks.
- Bind opportunity cards and full details to the Frappe asset projection.
- Add the RC7-style dynamic survey sketch and dimension panel to opportunity details.
- Add map-to-detail and detail-to-map navigation.
- Wire the staff CAD calibration/review UI to the existing server API.
- Add tests for map visibility, detail data binding, unverified suppression, reviewer permissions, calibration residuals and geometry approval.

### M2 — Asset schema and evidence parity
- Reconcile missing asset fields and child tables against RC7.
- Add evidence/document metadata, bilingual content, utilities/safety, structure, license and commercial terms.
- Keep private/internal fields out of public APIs.

### M3 — Project and service parity
- Implement all 13 project stages and five optional workstreams.
- Implement the 13 service families and seven workflows with persisted Frappe records, assignment and review gates.

### M4 — Supporting business modules
- Implement and test feasibility, engineering and economic comparison tools, expert vetting, procurement, international services, accommodation, community rooms, finance, market intelligence, greetings and reporting/export.

### M5 — Release validation
- Run Frappe v16 + MariaDB runtime tests, permissions and ownership tests, portal/browser smoke tests, Arabic/English RTL/LTR checks, mobile map checks, A4 print/export tests and full project lifecycle tests.
- Verify the exact deployed preview URL and deployment SHA before presenting a preview as updated.
- Do not modify EGID1, production data, or external domain configuration during this work.

## 6. Acceptance checklist

- [ ] RC7 source files retained unchanged and their hashes recorded.
- [ ] V16 remains the only product UI and Frappe remains authoritative.
- [ ] Opportunity cards show map/location actions for eligible records.
- [ ] Opportunity details show dynamic plot geometry and dimension labels.
- [ ] Calibration UI uses multi-point server-side affine calibration, not one-pin approximation.
- [ ] CRS, units, residuals and approval status are visible.
- [ ] Public map shows only published assets with verified coordinates.
- [ ] Public polygons appear only after calibration Approved AND boundary Verified.
- [ ] Google/Apple links open the correct external map references.
- [ ] All 13 project stages and 13 service families are mapped and status-tracked.
- [ ] Seven workflows have persisted states and tested role gates.
- [ ] Supporting module parity register is completed.
- [ ] Static and Frappe v16 runtime checks pass on the exact final commit.
- [ ] Preview deployment SHA and live URL are verified before release communication.

## 7. Source-derived vs implementation-derived facts

- RC7 page names, content lists, stage titles, service families, workflow labels, Plot 18 labels/coordinates/dimensions and UI affordances above are extracted from the uploaded HTML/ZIP.
- The description of the current V16 CAD/API/map foundation is based on repository source files on `EGID-UNIFIED-FRAPPE-CORE`.
- The gap register is an engineering comparison between those two sources. A gap marked confirmed is not considered implemented merely because the RC7 HTML contains a static control or because a Frappe module directory exists.
