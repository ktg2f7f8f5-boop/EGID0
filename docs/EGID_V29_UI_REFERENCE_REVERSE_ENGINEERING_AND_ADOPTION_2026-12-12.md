# EGID v29 UI Reference — Reverse-Engineering Findings and Adoption Plan

**Date:** 12 December 2026  
**Repository:** `ktg2f7f8f5-boop/EGID0`  
**Branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Reference artifacts (frozen; do not edit):**
- `EGID3_index_v29_single.html`
- `EGID3_final_v29_patched.zip`
- Related archive also present in Library: `EGID3_final_v29.zip`

**Purpose:** Extract reusable product, UX, content and operating capabilities from the frozen EGID v29 prototype. This document is an adoption specification, not a declaration that the prototype is production-ready or that every described capability is already implemented in Frappe.

## 1. Executive decision

Keep the v29 HTML and ZIP artifacts immutable as reference evidence. Adopt their strongest UX and domain concepts into the existing EGID Frappe-first architecture, selectively and behind the existing security, workflow and data-ownership contracts.

- Frappe v16 remains the application and system-of-record foundation.
- Do not reintroduce React or create a second application/backend.
- Do not copy the prototype's JavaScript state, localStorage persistence, demo authentication, hard-coded business rules or browser-side privileged behavior into production.
- Rebuild the accepted experience as maintainable portal pages/components connected to Frappe DocTypes, workflows, permission checks and APIs.
- The frozen prototype remains a visual and behavioral reference; it is not a new canonical data source.
- No production publishing, database migration, GIS activation or live financial/legal rule changes are authorized by this extraction.

## 2. What was reviewed and evidence limits

The Library contains the named single-file HTML prototype (approximately 732 KB) and the patched ZIP archive (approximately 1.44 MB), both uploaded on 12 December 2026. The HTML was available for text inspection and contains a responsive Arabic RTL shell, English LTR mode, dark/light themes, navigation, page rendering, demo state, domain data and appended enhancement scripts.

The archive's raw bytes were not available through the current file-access path, so this review does not claim to have unpacked and audited every ZIP member. The HTML is the primary inspected source. The separate later HTML artifact `EGID___بوابة_مصر_للتنمية_الصناعية__نسخة_تجريبية_.html` was also surfaced in the Library and contains later additions (including a V30/RC6 enhancement block); those later additions are treated as candidate ideas, not automatically as part of the frozen v29 baseline.

The prototype is a browser-side demonstration. Its UI, local data and telemetry must not be interpreted as proof of live backend integration, real visitor analytics, secure authentication, real payment processing, legally approved fees or verified official data.

## 3. Reusable experience and design system

Adopt these visual/interaction patterns after visual regression against the frozen reference:

1. Arabic-first RTL with a deliberate English LTR switch; preserve direction-aware spacing, icons, navigation and text alignment.
2. Dark and light themes using semantic design tokens rather than scattered literal colors.
3. Mobile-first shell with safe-area insets, compact top bar, bottom navigation, responsive cards and landscape handling.
4. Predictable page container with independent vertical scrolling, contained overscroll and stable transitions (avoid layout shift/jitter).
5. Reusable cards, grouped list rows, status labels, KPI tiles, chips, progress indicators, data tables, drawers and bottom sheets.
6. Clear back/home navigation and page context/breadcrumb indication on nested screens.
7. Forms sized to their content, with bounded text areas and internal scrolling; long forms should use sections or progressive steps rather than expanding the page without control.
8. Consistent empty, loading, error, unavailable, unverified, pending-review and success states.
9. Accessible controls: keyboard focus, labels, adequate contrast, reduced-motion support, semantic buttons/links and touch targets.
10. Print-specific layouts separate from screen UI, with bilingual A4 output where applicable.

The visual shell must remain independent of Frappe Desk styling. Frappe is the backend and staff operations foundation; the customer-facing EGID portal retains its own product identity.

## 4. Product capabilities worth adopting

### 4.1 Unified project workspace

The prototype presents a single project context linking project profile, requests, service providers and progress. Adopt this as a canonical Project Workspace:

- One project record with owner/organization scope, activity, location, target capacity, budget range, target dates and current lifecycle state.
- Linked opportunity/asset, brokerage case, service requests, consultations, licensing tasks, engineering deliverables, procurement items, finance references, documents and activity timeline.
- A clear next action, responsible party, due date, blockers, dependencies and approval state.
- Role-filtered views: client sees their own project and client-safe milestones; staff sees assigned work; supervisors see queues; owner/admin sees authorized oversight.
- No duplicate project records for each service. Service requests remain linked children/related records under the canonical project.

### 4.2 Industrial opportunity and asset experience

Adopt:
- Search/filter by governorate, city, industrial zone, asset type, area, transaction type, activity suitability and verification/publication status.
- Asset detail page with structured facts, documents checklist, utility/permit status, location evidence and inspection request.
- Side-by-side comparison of up to three selected assets, with explicit unknown/unverified values.
- A clear distinction between asking price, indicative estimate, confirmed commercial offer and negotiated final terms.
- EGID-controlled intake, review, verification and publication. No open self-publishing marketplace.

Do not copy any sample asset, plot coordinate, area, price or verification stage from the prototype as a real record without source evidence and human verification.

### 4.3 Brokerage and deal room

Adopt a guided deal room linked to the industrial asset and client/project:
- Qualification and mandate/intake.
- Inspection request and appointment confirmation.
- Offer submission and version history.
- Negotiation log with actor, date, status and attachments/notes.
- Reservation/letter of intent and contract milestones.
- Commission basis, calculation snapshot, invoice reference and payment reconciliation.
- Close as successful, cancelled or expired, with reason and next-step conversion to a Project Workspace.

Each transition must be a Frappe Workflow action with server-side authorization, audit event and required-field validation. Do not treat a visual progress indicator as a completed legal or financial action.

### 4.4 Service catalogue and responsibility matrix

The prototype's responsibility matrix is valuable. Implement it as project-specific structured data, not a global browser preference.

For every service and actionable task, capture:
- Responsibility: EGID / client internal team / approved external provider / not required or deferred. Preserve the project's existing responsibility vocabulary; any fifth prototype option must be reviewed and mapped before adoption.
- Named accountable owner and assigned user/provider where relevant.
- Required/optional flag, status, planned start, due date, SLA, dependencies, estimated cost, approved budget, deliverable, evidence/document and approval.
- Change history: previous responsibility, new responsibility, actor, timestamp and reason.

The matrix must include the complete EGID service scope: feasibility and consulting; industrial real-estate brokerage; company setup and licensing; legal; engineering/design; construction/contracting; production lines/equipment; accounting/tax/finance; procurement/supply; HR/labor; transport/logistics; quality; marketing/sales/distribution/export; operations/maintenance/expansion.

### 4.5 Licensing and official-reference hub

Adopt a licensing/compliance workspace with:
- Activity-specific requirements checklist.
- Authority, permit/license type, responsible party, submission date, reference number, status, expiry/renewal date, evidence and next action.
- Official external links as references, each with source owner, last-checked date and link status.
- Explicit separation between official authority information, EGID guidance and third-party professional advice.

Links visible in the prototype (IDA, GAFI, Made in Egypt and others) must be checked against the official authority domain and current destination before being published. A link in a demo data array is not evidence that it is current or authoritative.

### 4.6 Operational workflows

The prototype includes a catalogue of seven workflow identifiers (WF-1 to WF-7) with owner/SLA labels. Adopt the idea of a workflow catalogue and service-level visibility, but do not copy unverified SLA durations or treat static labels as running workflows.

For every workflow define: trigger, entry criteria, steps, owner, reviewer/approver, required inputs, deliverables, SLA clock rules, dependencies, exception paths, notifications, audit events and exit criteria. Implement using Frappe Workflow, Assignment Rules, ToDo, notifications and server-side validation where appropriate.

### 4.7 Print, export and reporting centre

Adopt a centralized print/export experience:
- Current-page print/PDF.
- Standard bilingual A4 project, asset, service, consultation, deal and management reports.
- CSV export for explicitly authorized datasets.
- Multi-sheet spreadsheet exports with named sheets, stable column definitions, date/currency formats and an export timestamp.
- Export audit record: actor, role, purpose, scope, filters, time and result.
- Permission-aware exports that cannot bypass row-level access or expose unrelated client information.

Use Frappe Print Formats and report/export facilities or a controlled server-side export service. Do not rely on HTML files with an `.xls` extension as a production Excel workbook.

### 4.8 Management analytics and visitor telemetry

The prototype's visitor/click/path report is a useful concept for product analytics, but the inspected implementation is local/browser telemetry. It is not live, cross-user analytics and can be reset or manipulated by the browser.

Adopt only after privacy review:
- Aggregate page views, funnel steps, conversion events, search outcomes and service-request completion.
- Exclude passwords, tokens, personal message bodies, document contents and sensitive contact details.
- Minimize identifiers; define retention, access and consent/notice requirements.
- Distinguish synthetic preview traffic from real traffic.
- Provide owner-only dashboards and audited exports.
- Never label browser-local counters as "live visitors" or production analytics.

### 4.9 Legal, policy and knowledge pages

Adopt a centrally managed, bilingual content hub for:
- About EGID and service scope.
- Privacy notice and data-processing purposes.
- Terms of use.
- Brokerage and commission policy.
- Consultation and appointment policy.
- Verification and publication methodology.
- Complaints/contact and escalation.
- Disclaimers and source/update dates.

All legal, tax, commission, VAT and regulatory statements require review by the authorized EGID/legal/tax owner before publication. Prototype text is draft content only.

## 5. Features requiring redesign or exclusion

| Prototype feature | Decision | Reason / required treatment |
|---|---|---|
| localStorage as the main application state | Reject for business data | Browser storage is not an authoritative or shared database. Keep only non-sensitive preferences and disposable demo fixtures. |
| Client-side role switching / demo login | Reject for authenticated production | Roles and permissions must be derived and enforced server-side by Frappe. |
| Owner PIN/hash or privileged checks in browser JavaScript | Reject | Secrets and privileged authorization cannot be protected in client code. |
| Local AES-GCM/PBKDF2 vault | Do not adopt as the system document store | Browser-side encryption does not replace server access control, private storage, key management, backups or audit. |
| Fixed commission, consultation percentage or VAT constants | Do not adopt as live rules | Commercial terms and tax treatment are governed by approved EGID policy and applicable law; use versioned server-side configuration and reviewed invoice logic. |
| Fixed engineering ratios, utility estimates, land prices or ROI assumptions | Do not adopt as authoritative | They vary by activity, authority, location, date and project evidence. Display only sourced assumptions with provenance and review date. |
| Coordinate conversion/calibration and CAD/DXF/GeoJSON import | Defer | Requires authoritative CRS, survey control points, geometry validation, provenance and specialist review. GIS is explicitly deferred and must not block core delivery. |
| Prototype's 14-stage verification counter | Reconcile before use | Adopt the verified review-gate concept, but align actual stages and evidence to EGID's approved verification workflow. |
| Static seven-workflow/SLA catalogue | Rebuild | Define actual state machines, owners, timing, dependencies and exception paths in Frappe. |
| Prototype analytics presented as live | Redesign | Use privacy-reviewed server-side analytics and clearly labelled aggregate metrics. |
| Unreviewed external links and legal copy | Verify before publication | Validate official source, destination, date and legal accuracy. |
| AI advisor directly serving customers | Keep behind existing EGID AI policy | Internal assistant may research, classify, draft and recommend; official client replies and sensitive decisions remain human-reviewed and approved. |

## 6. Frappe implementation mapping

| Adopted experience | Frappe implementation direction |
|---|---|
| Project Workspace | Existing EGID Project DocType and linked child/related records; timeline and role-filtered portal view |
| Asset catalogue and comparison | EGID Industrial Asset + verification/publication workflow + permission-aware query |
| Deal Room | Brokerage Case, Offer/Negotiation records, inspection appointments, commission and invoice references |
| Responsibility matrix | Project Service Assignment / Project Task child records with controlled responsibility enum and audit history |
| Licensing hub | Licensing Case / Permit records and workflow; official reference catalogue |
| Workflow catalogue | Frappe Workflow, Assignment Rules, ToDo, notifications and SLA/escalation jobs |
| Print/export centre | Frappe Print Formats, Query/Script Reports, permission-aware export endpoint |
| Analytics | Server-side aggregate event model or approved analytics integration, privacy and retention controls |
| Legal/knowledge hub | Versioned bilingual content records with draft/review/approved/published lifecycle |
| AI support | Existing EGID assistant API and knowledge controls; no direct autonomous client communication |

Before adding new DocTypes, inspect the current branch's existing DocTypes, APIs, workflows and reports. Extend an existing canonical object where it already represents the same business concept. Avoid duplicate entities and dual-write paths.

## 7. Acceptance criteria

### Experience
- Arabic RTL and English LTR work across all adopted screens.
- Dark/light themes are consistent.
- iPhone safe-area, compact portrait, tablet, desktop and landscape layouts pass.
- Nested navigation, back/home, drawers and sheets work without jitter or scroll trapping.
- Textareas and long forms remain bounded and usable.
- Empty, loading, error, unavailable, unverified and review states are explicit.

### Business and data
- Project Workspace shows one canonical project with linked work, milestones and responsible parties.
- Asset comparison never hides unknown or unverified values.
- No asset is published without the configured human verification gate.
- Brokerage actions have audit history and controlled state transitions.
- Responsibility changes retain actor, time and reason.
- Licensing and service tasks retain owner, dates, evidence, dependencies and approval.
- Reports and exports obey Frappe permissions and tenant/owner scope.

### Security and operations
- No secrets, privileged claims or authoritative records are stored in browser code/localStorage.
- All writes validate session, CSRF, role, ownership and state transition on the server.
- Private documents are served only after permission checks.
- Analytics are privacy-reviewed and do not expose sensitive content.
- Demo data is isolated from operational data.
- Automated tests cover permissions, workflow transitions, exports and Arabic/English portal journeys.

## 8. Implementation order

1. **P0 — Reference preservation and visual contract:** keep the original artifacts frozen; record tokens, navigation, components and page inventory; establish screenshot/interaction regression checks.
2. **P1 — Core experience parity:** responsive shell, language/theme, navigation, shared page components, empty/loading/error states and bounded forms.
3. **P1 — Project Workspace and service responsibility:** connect to existing canonical Frappe project/service/task models; fill schema gaps only after inventory.
4. **P1 — Asset and brokerage journey:** catalogue, verification, comparison, inspection, deal room and controlled commission/invoice references.
5. **P2 — Licensing and workflow catalogue:** implement actual authority/checklist records, assignment, SLA and escalation.
6. **P2 — Print/export:** bilingual A4 templates and permission-aware reports.
7. **P3 — Privacy-reviewed analytics and content hub.**
8. **Deferred — GIS/CAD automation and any advanced spatial conversion until core workflow, data ownership and validation are complete.**

## 9. Change control and current status

- This extraction document is the only project change made by this review.
- The HTML and ZIP reference artifacts remain untouched.
- No frontend code, DocTypes, database schema, production data, deployment configuration or production site was changed.
- No claim is made that the ZIP's full internal file list has been audited; its raw-byte materialization was unavailable in this review.
- Next engineering step: reconcile this adoption matrix against the current Frappe DocTypes/API/workflow inventory, identify existing implementations and gaps, then implement the highest-priority accepted slice with tests on this branch only.
