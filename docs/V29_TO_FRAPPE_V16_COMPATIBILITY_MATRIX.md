# EGID v29 → Frappe v16 Compatibility & Migration Matrix

**Status:** Architecture assessment completed; implementation backlog defined.  
**Reference:** User-supplied Library artifact `EGID3_index_v29_single.html` (single-file HTML reference; preserve unchanged).  
**Target:** `frappe_app/egid_core`, Frappe Framework v16.  
**Repository branch:** `EGID-UNIFIED-FRAPPE-CORE` (this document is introduced on a review branch).  
**Non-goals:** No changes to EGID1, no production cutover, no PostGIS activation, no second database, no React reintroduction.

## 1. Executive decision

v29 is compatible as a **product/UI and workflow reference**, not as a deployable Frappe application. Do not embed the whole HTML file in a Frappe Page or copy its browser-side state/authentication model. Rebuild its screens as Frappe Web Portal pages and staff workspaces, map domain records to the existing EGID DocTypes, and enforce every permission and transition on the server.

The repository already contains a Frappe app scaffold and meaningful domain implementation. This is not a greenfield port. The correct work is a **gap-led integration**: reuse existing DocTypes/APIs/tests, add only missing domain records and screens, and avoid duplicate models.

## 2. Evidence-based target baseline

The current app declares these modules in `frappe_app/egid_core/modules.txt`:

- EGID Core
- EGID CRM
- EGID Assets
- EGID Brokerage
- EGID Services
- EGID Projects
- EGID Finance
- EGID Compliance
- EGID Operations
- EGID Governance

The current `hooks.py` establishes Frappe Desk as the staff interface and Frappe Web Portal as the customer/expert interface. It also declares owner-scoped permission hooks for projects, asset inquiries and service requests, and restricts customer portal navigation to the EGID Client role.

Existing domain records confirmed in the app include:

- `EGID Industrial Asset`, `EGID Asset Inquiry`
- `EGID Brokerage Case`, `EGID Brokerage Mandate`, `EGID Brokerage Offer`, `EGID Brokerage Deal`, `EGID Brokerage Commission`, `EGID Brokerage Viewing`, `EGID Brokerage Payment Receipt`
- `EGID Project`, `EGID Project Milestone`, `EGID Project Reference`, `EGID Project Responsibility`
- `EGID Service Catalog Item`, `EGID Service Request`, `EGID Consultation Day Lock`
- `EGID License Compliance Record`
- `EGID Client Onboarding`

The Frappe app already has full-lifecycle tests covering service request → project → licensing/compliance → milestone transitions → owner-only portal visibility, and verified asset → inquiry → brokerage case/mandate/offer/deal → project conversion and commission snapshot. These are the foundation for v29 parity tests, not a substitute for them.

## 3. v29 feature-to-Frappe migration matrix

| v29 area / user journey | Target Frappe surface | Existing records / implementation | Decision and remaining work |
|---|---|---|---|
| Arabic/English, RTL/LTR, theme, mobile navigation | Shared Portal shell + Desk workspace assets | App shell and CSS foundations exist in the repository; confirm the actual Frappe portal shell before porting each component | **Reuse design tokens and interaction patterns.** Rebuild layout responsively in Frappe templates/assets; do not transplant the single-file script wholesale. Test Arabic and English at phone/tablet/desktop widths. |
| Welcome, registration, login, account | Frappe authentication + Web Form/Portal | Frappe User and EGID Client Onboarding | **Replace v29 auth.** No role selector or local owner PIN may grant authority. Account role and capabilities must come from the authenticated Frappe session. |
| Industrial opportunities and property cards | Customer Portal catalogue | EGID Industrial Asset | **Reuse.** Show only verified and published records; public/guest views are read-only and must not expose internal notes or unverified coordinates. |
| Add / submit industrial asset | Portal form → server API | EGID Industrial Asset and asset API | **Reuse with field parity audit.** Validate area, currency, city, transaction, location, source and consent on server. Submission remains Pending Review / Unpublished until EGID approval. |
| Property detail, map and comparisons | Portal detail view + map component | EGID Industrial Asset location fields; coordinate review in existing workflow bridge | **Partial.** Audit all v29 attributes against the DocType. No fabricated pins. Add explicit unavailable/unverified states, coordinate provenance, map tile failure state and manual fallback. |
| NUCA coordinate conversion, CAD / GeoJSON / CSV import | Restricted staff tool + staged import DocType/service | No verified end-to-end Frappe import implementation established by this assessment | **Rebuild separately.** Stage and validate imported data; never write imported coordinates directly to a published asset. Require CRS/source, geometry validation, preview, reviewer approval and audit trail. Defer PostGIS dependency. |
| Brokerage pipeline / 10-stage deal journey | Desk workspace + portal-safe status view | EGID Brokerage Case, Mandate, Offer, Deal, Viewing, Payment Receipt, Commission | **Reuse existing domain.** Map each v29 stage to current server transitions; don't duplicate the 10-stage sequence in browser-only state. Verify mandate, offer acceptance, completion, cancellation and audit transitions. |
| Project lifecycle / project overview | Project workspace + customer portal | EGID Project, Project Milestone, Project Reference | **Reuse.** One canonical project per source conversion; link source request/deal, assets, licenses and services. Keep internal fields out of customer responses. |
| Responsibility matrix / service ownership | Project child table | EGID Project Responsibility | **Reuse.** Already supports service area, Required/Optional/Not Required/Deferred, responsible party, assigned user, vetted provider, agreement, status, dates, cost, evidence and notes. Confirm rules: Deferred cannot start; completion requires responsibility and evidence where required. |
| Service catalogue and requests | Portal catalogue + Frappe forms | EGID Service Catalog Item, EGID Service Request | **Reuse.** Map v29 service categories to catalogue records; requests must retain contact details, channel/window, consent snapshot and project linkage. |
| Licensing / permits / compliance | Project-linked staff workspace + client status view | EGID License Compliance Record | **Reuse.** Preserve authority, type, activity, stage, responsibility, requirement status, cost, documents and forward-only status transitions. |
| Consultation booking / 60-minute session | Portal booking + server lock + finance review | EGID Service Request consultation fields, EGID Consultation Day Lock, Event | **Reuse and complete.** Keep manual transfer-reference review before confirmation; protect against concurrent booking collisions and duplicate confirmation. |
| Commission calculator / 3-way economics | Controlled calculator service + versioned settings | EGID Brokerage Commission snapshot exists; no confirmed v29 economic scenario model mapping | **Partial / rebuild.** Separate indicative calculator from approved commercial terms. Rates, tax, currency and assumptions are versioned settings with effective dates and approver. Never hard-code v29 sample values as policy. |
| Legal, accounting, tax, engineering, construction, procurement, labor, logistics, marketing, export, operations | Service catalogue + project responsibility + service request | Service Catalog Item, Service Request, Project Responsibility | **Reuse taxonomy; audit completeness.** Create missing catalogue records, not parallel bespoke workflows for each category unless a real domain process requires one. |
| Documents / private vault | Frappe private File + linked document metadata and access checks | Attach fields and private-file patterns exist in several DocTypes; a general secure vault was not verified | **Partial / rebuild.** Store metadata and ownership in Frappe; private storage only. No browser-only encrypted local vault as the authoritative repository. Apply file type/size limits, authorization, retention and audit. |
| Communications / notes / activity | Frappe Communication, Comment and controlled official-reply workflow | Existing request/project communications and permission hooks | **Reuse selectively.** Customer messages and official replies remain separate; internal Notes/Comments/Activity are staff-only where marked internal. No AI or agent sends client-facing messages autonomously. |
| Admin console / content management | Frappe Desk workspaces, roles, reports and settings | EGID role/capability and permission infrastructure exists | **Rebuild natively.** UI hiding is never authorization. No client-side admin PIN or role dropdown. Use server-side permissions, workflow actions and audit events. |
| AI assistant / agents | Internal staff-only Frappe workspace and audited server APIs | Existing assistant governance and internal-access tests | **Constrained integration.** Internal analysis, review, draft and quality assurance only. No direct client conversation, approval, publication, payment or sensitive action by an agent. Human review is mandatory. |
| Reports / print / PDF / Excel | Frappe reports and print formats | Existing report/export foundations must be inspected per report | **Partial.** Rebuild bilingual A4 print formats and Excel exports from authoritative Frappe records; test RTL pagination, totals and permissions. |
| Demo / sample data | Isolated fixtures or clearly marked demo site | Existing automated fixtures and preview data | **Keep isolated.** No synthetic demo records in production tables; label every sample and prevent its use in real commission, reporting or operational decisions. |

## 4. Data model mapping and rules

| Domain concept | Canonical record | Linking rule |
|---|---|---|
| Person / account | Frappe User + EGID Client Onboarding | User identity is authoritative; never trust a client-supplied owner ID. |
| Industrial asset | EGID Industrial Asset | One record per asset; publication requires EGID verification. |
| Asset inquiry | EGID Asset Inquiry | Must link to the asset and authenticated owner/request context. |
| Brokerage file | EGID Brokerage Case | A qualified case may have a mandate, offers, viewings and a deal. |
| Brokerage mandate | EGID Brokerage Mandate | Written approval and validity period gate controlled brokerage actions. |
| Offer / deal / commission | EGID Brokerage Offer / Deal / Commission | Deal derives from accepted offer and approved mandate; commission snapshots the approved terms. |
| Project | EGID Project | One canonical project; source references are linked, not copied into duplicate project tables. |
| Project task / responsibility | EGID Project Responsibility child row | Must be attached to its project and follow responsibility/status validation. |
| Project milestone | EGID Project Milestone | Stage transitions are forward-only and recorded. |
| Service / consultation | EGID Service Catalog Item / Service Request | Request can be linked to a project; consultation payment remains manually reviewed. |
| License / approval | EGID License Compliance Record | Must be linked to the project and maintain status/evidence history. |
| Files | Frappe File (private) + domain attachment fields | File access follows parent-document authorization; no public file URL for private evidence. |
| Operational activity | Frappe Version / Comment / Communication / dedicated audit event | Internal activity must not leak into customer portal payloads. |

**No dual-write:** during any domain migration, define one authoritative writer. Reconcile legacy data before enabling writes in Frappe. Do not synchronize the same record bidirectionally between Supabase and Frappe.

## 5. Critical v29 assumptions that must not be promoted to production policy

The reviewed v29 reference contains sample coordinate values and a reference plot (AST-18), logistics-distance calculations, sample commission/tax assumptions and local encrypted-vault behavior. These are reference/demo values, not verified EGID property facts, legal tax advice, approved commission policy or a production document vault.

In particular:

- The v29 sample commission rate, VAT percentage, prices, construction assumptions and utilization ratios must be moved into versioned, approved settings only after business/accounting/legal validation.
- Coordinate conversion must declare the source CRS / NUCA grid parameters and be checked against a known control point. A numeric result alone is not proof of survey accuracy.
- CAD/DXF support must distinguish drawing coordinates from georeferenced coordinates. Require explicit CRS and a validation preview.
- Haversine proximity is a straight-line estimate, not a road travel time or logistics quote.
- Client-side encryption in a browser is not a replacement for Frappe's private file access controls, backup, retention and audit.
- All customer-facing values must show a clear status such as Verified, Not Verified, Not Available, Under Review or Indicative; never silently substitute assumptions.

## 6. Security and governance acceptance criteria

1. Every create/read/update/submit/approve/publish/close operation is checked on the server using Frappe permissions and domain-specific authorization.
2. A client sees only their own requests, projects and explicitly customer-visible status/evidence.
3. Experts and external providers see only records explicitly assigned to them and only the fields required for delivery.
4. Only authorized EGID staff can verify/publish assets, approve mandates, accept offers, review payments, confirm appointments, approve licenses or close commissions.
5. Internal notes, reviewer comments, finance notes, AI traces and staff activity are excluded from customer APIs and portal payloads.
6. Workflow transitions reject invalid, backward, deferred-start and responsibility-free completion attempts.
7. Sensitive changes produce attributable audit records; drafts and approvals have distinct actors where required.
8. File download checks parent-record access on every request; storage remains private.
9. AI tools are internal-only, advisory and auditable; human approval is required for consequential actions.
10. Arabic/English content, RTL/LTR layouts and print exports are tested independently.
11. No secrets, service-role keys, private file URLs or authorization decisions are placed in browser bundles.
12. EGID1 and the frozen v29 reference remain unchanged.

## 7. Delivery plan and gates

### Gate A — inventory and parity (this document)
- Preserve and checksum/reference v29.
- Inventory screens, fields, local state, calculations, routes and browser-side side effects.
- Compare each item with existing Frappe DocTypes, APIs, permissions and tests.
- Mark each as Reuse, Adapt, Rebuild, Defer or Reject.

### Gate B — close model/API gaps
- Add only missing DocTypes and server methods after confirming no existing equivalent.
- Define field-level mapping and migration/rollback rules.
- Add validation and permission tests before exposing a portal form.
- Keep PostGIS deferred; use coordinate metadata and controlled imports until a separately approved GIS phase.

### Gate C — rebuild interface in Frappe
- Implement the customer/expert portal using Frappe web templates/pages and native session.
- Implement staff workflows in Frappe Desk workspaces.
- Reuse v29 visual language, content hierarchy, labels and responsive behavior without copying its authentication/state architecture.

### Gate D — acceptance and release
- Run Frappe v16 + MariaDB tests, frontend/portal contract tests and permission tests.
- Execute a full project journey: inquiry → verified asset/brokerage → mandate/offer/deal → project → responsibilities → feasibility → licensing → engineering/construction/procurement → operation/expansion.
- Test mobile Safari, desktop, Arabic/English, print/PDF/Excel, file privacy, map fallback and error states.
- Only then approve a domain-by-domain cutover. GitHub Pages success is not production readiness.

## 8. Implementation backlog (ordered)

| Priority | Work item | Output / exit condition |
|---|---|---|
| P0 | Field-level v29 inventory | Screen/field/action inventory linked to exact Frappe target or explicit gap. |
| P0 | Existing DocType/API audit | Confirm field parity and avoid duplicate records; tests prove server-side authorization. |
| P0 | Portal journey parity | Customer can submit and track request/project without seeing staff-only content. |
| P1 | Project responsibility and lifecycle parity | Every required service area can be assigned, scheduled, costed, evidenced and closed with valid transitions. |
| P1 | Brokerage UI parity | Controlled 10-stage journey mapped to existing server workflow and commission snapshots. |
| P1 | Service/licensing/consultation parity | Catalog, linked requests, licensing records and payment-reviewed booking operate end-to-end. |
| P2 | Maps and CAD import | Staged import, CRS declaration, validation, review and graceful map fallback. |
| P2 | Economic calculators | Versioned assumptions, explicit indicative labels, approval and test vectors. |
| P2 | Secure document workspace | Private files, access checks, retention and audit. |
| P2 | Bilingual print/export | A4 PDF and Excel output verified for RTL/LTR and access controls. |

## 9. Definition of done

v29 is considered integrated only when each in-scope screen/action is mapped to an implemented Frappe page, DocType, server method or report; its data persists in the canonical Frappe record; server-side permissions and workflow transitions are tested; customer/staff visibility is verified; Arabic/English and mobile behavior pass; and the complete end-to-end lifecycle tests pass.

A screenshot, static preview, successful Vite build or a locally stored browser change does not satisfy this definition.

---
**Implementation constraint:** This assessment does not authorize replacing the existing EGID interface or migrating all domains at once. Deliver in small, reviewable PRs on EGID0. Keep EGID1 and the v29 source artifact frozen.
