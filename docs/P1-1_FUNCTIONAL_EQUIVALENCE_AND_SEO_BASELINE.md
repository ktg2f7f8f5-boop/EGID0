# P1-1 — Functional equivalence and SEO baseline

**Status:** inventory baseline; no application routing, entrypoint, or production SEO behavior changed.  
**Branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Baseline reviewed:** current branch head at the start of P1-1 (post-P0-3).  
**Purpose:** prevent loss of legacy functionality while consolidating the React application and preparing public SEO routes.

## 1. Executive findings

- The root `index.html` is a substantial standalone HTML/JavaScript application (5,049 lines; approximately 896 KB). It is not merely a splash page.
- The React application is `App.tsx` (1,401 lines; approximately 155 KB) and currently exposes ten top-level sections: `overview`, `sectors`, `experts`, `properties`, `services`, `requests`, `projects`, `bookings`, `dictionary`, and `admin`.
- Vite currently builds two entrypoints: the legacy root page and `src/app-entry.html`, emitted as `app/index.html`. The React entry HTML contains `noindex, nofollow`; it is not currently the public SEO landing page.
- Legacy route identifiers include operational workflows that are not represented as equivalent standalone React sections. A similarly named section is not evidence of behavioral parity.
- The old page includes localStorage/demo-only state and role simulation. Such behavior is not an acceptable authorization substitute and must not be copied into the Supabase-backed React workflows.
- The current production canonical origin/domain is not established in the repository evidence reviewed. Do not invent absolute canonical, hreflang, or sitemap URLs until the approved public origin is supplied/configured.

## 2. Legacy-to-React route equivalence

Legend:
- **Covered (section):** a React top-level section exists for the same broad purpose.
- **Partial:** React contains related functionality, but the legacy workflow or interaction is not demonstrated as equivalent.
- **Not found:** no equivalent React section/workflow was identified in this source review.
- These are source-level findings, not a browser acceptance test.

| Legacy view / route | React counterpart | Finding | Required parity decision |
|---|---|---|---|
| `home` | `overview` | Partial | Compare hero, metrics, quick access, activity, AI banner and action destinations. |
| `map` | None identified | Not found | Defer GIS/PostGIS-dependent behavior; retain a clearly marked future integration, not a fake map. |
| `calc` | None identified | Not found | Inventory engineering/financial calculator inputs, formulas, outputs and disclaimers before deciding whether to port. |
| `opps` | `properties` | Partial | Compare opportunity discovery, filters, search, comparison, eligibility and verification labels. |
| `opp` | Property detail / brokerage request | Partial | Verify detail fields, evidence, map links, request creation and approval boundaries. |
| `deal` | Brokerage cases and admin brokerage workflow | Partial | Legacy 10-stage deal lifecycle, negotiation, offer, POA and closing are not proven equivalent. |
| `projects` | `projects` | Partial | React has project-file create/list/status; legacy 8-stage and 13-stage lifecycle and stage actions are not demonstrated. |
| `stage` | None identified | Not found | Preserve stage notes, completion evidence, audit history and stage transition controls if approved. |
| `services` | `services` | Covered (catalog only) | Verify category coverage, service detail and request handoff; catalog presence alone is not full parity. |
| `svc` / `egidsvc` | Service cards and request flow | Partial | Confirm detailed service page, eligibility, intake fields, attachments/evidence and status. |
| `consult` | `bookings` | Partial | React includes 60-minute booking and manual transfer review concepts; compare slot selection, reference capture and confirmation states. |
| `workspace` | Requests, projects and bookings | Partial | No single consolidated workbasket/cart equivalent was identified; decide whether it is still a product requirement. |
| `acc` | Supabase auth/session controls | Partial | Compare sign-in, sign-up, role switching, profile, logout, password recovery and account state. Never port local role simulation as authorization. |
| `admin` | `admin` | Partial / broader React brokerage controls | React includes requests, projects, expert approvals, property inventory, brokerage cases, mandates, viewings, offers, deals, commissions, audit and payment review. Compare every legacy admin capability and role gate. |
| `settings` | `UiFoundation` plus language/theme controls | Partial | Theme and language exist; compare notifications, PWA install, demo reset, contact preferences and persistence. |
| `lic` | No dedicated React section identified | Not found | Licensing/approvals lifecycle is not equivalent to the general service catalog. |
| `rooms` / `room` | Request messages only | Not found / partial | Legacy team rooms and member access are not equivalent to client-request messaging. |
| `fin` | Payment review and brokerage commissions in admin | Partial | No complete finance workspace/ledger, reconciliation or reporting parity demonstrated. |
| `hr` | Expert profiles only | Not found / partial | Expert directory is not equivalent to HR, labor and workforce management. |
| `supply` | None identified | Not found | Procurement/supplier catalog and RFQ workflow require a separate decision. |
| `comms` | Contact channels and request messages | Partial | Generic customer-service conversation/channel workflow is not demonstrated end-to-end. |
| `export` | Print-oriented report surface | Partial / unverified | CSV, multi-sheet Excel and JSON backup/export parity must be checked; do not claim parity yet. |
| `more` | Main navigation | Partial | Legacy secondary navigation is an aggregator, not a standalone React feature. Check each destination separately. |
| `legal` | None identified | Not found | Dedicated legal contracts, POA and legal case workflow not identified. |
| `egidstage` | `projects` | Partial | A project list does not replace the lifecycle/stage workflow. |
| `entities9` | `sectors` | Partial / unverified | React sector intelligence is present; legacy entity-network visualization and its interactions are not established as equivalent. |
| `req_analyzer` | None identified | Not found | Request analysis/qualification tool requires a product decision and human-review controls. |
| `cms` | None identified | Not found | Legacy site-wide bilingual content editor is not represented by the current dictionary. |

## 3. Cross-cutting controls and shell comparison

| Capability | Legacy root application | React application evidence | P1-1 disposition |
|---|---|---|---|
| Arabic / English | Language toggle and bilingual content | `lang` state and bilingual dictionaries | Covered at application level; route-level language URLs still missing. |
| RTL / LTR | Runtime language-dependent layout | UI direction changes with language | Verify every modal, table, form and mobile navigation. |
| Dark / light | Theme toggle | `UiFoundation` theme persistence | Covered at basic level; visual parity test required. |
| Global search | Header search and multiple search helpers | Query state and section-level filtering | Partial; no proven cross-entity search parity. |
| AI assistant | Local/GPT/Gemini provider controls appear in legacy UI | No equivalent assistant surfaced in current React shell review | Not found; do not expose fake provider controls or browser API keys. |
| Notifications | Header bell, notification badge and read actions | No equivalent notification center identified | Not found / needs decision. |
| Workbasket/cart | Header cart opens workspace | Requests/projects/bookings are separate React sections | Partial; confirm whether consolidated workbasket remains required. |
| Print / export | Print/export hub, CSV, Excel and JSON actions | Print-friendly content exists; export parity not demonstrated | Partial / unverified. |
| Contact | Floating customer-service action and contact form | Configurable email/social links in `UiFoundation` | Partial; verify an official inbound request workflow. |
| Dictionary | Legacy glossary entry | React dictionary section and UiFoundation glossary | Covered in concept; verify database-backed definitions, search and admin governance. |
| PWA | Install prompt and service-worker/update handlers | React app entry and Vite output inspected; no React-entry manifest/SW parity established | Not found / unverified. |
| Mobile shell | Safe-area, bottom tabs, drawer, swipe, sheet and scroll controls | Responsive React styling and navigation | Partial; iPhone notch/safe-area and interaction QA required. |
| Authentication | Legacy in-page role selection/demo state | Supabase session and protected admin access | Different security model by design; React/Supabase is authoritative. |
| Admin roles | Legacy client-side role/demo controls | Server-backed admin access check | Must compare permission matrix; no client-side role toggle may grant privileges. |

## 4. High-risk feature groups requiring explicit acceptance tests

1. **Industrial asset lifecycle:** intake, 14-stage verification, document/evidence review, legal and utility checks, supervisor approval, owner approval and publication gate.
2. **Brokerage lifecycle:** client requirements, qualification, matching, mandate, agent assignment, human supervisor assignment, viewing, offer, deal, commission, closure and audit trail.
3. **Project lifecycle:** investor 8-stage view and internal 13-stage view, stage notes, completion evidence, responsible party, costs and deadlines.
4. **Licensing and compliance:** distinct licensing workflow, required documents, expiry and approval states.
5. **Finance:** booking transfer references, manual verification, brokerage commission calculation, reconciliation and audit.
6. **Communications:** client-owned request messages, separately governed official replies, voice notes and review/transcription.
7. **Admin governance:** role matrix, approvals, bilingual CMS/content governance, expert review, logs and data export.
8. **AI:** local/GPT/Gemini references in legacy UI must be evaluated against the approved human-supervised internal-agent model. No direct customer-facing autonomous replies and no client-side secrets.

## 5. SEO route and metadata design (proposal; not yet applied)

### Public route model

- Arabic public pages: `/ar/`, `/ar/sectors/`, `/ar/services/`, `/ar/industrial-properties/` and approved detail routes.
- English equivalents: `/en/`, `/en/sectors/`, `/en/services/`, `/en/industrial-properties/` and approved detail routes.
- Language alternates use `hreflang="ar-EG"`, `hreflang="en"` and `hreflang="x-default"` where an actual equivalent page exists.
- Every indexable public page receives a self-referencing canonical URL on the approved production origin.
- Do not create indexable URLs for drafts, pending verification, private customer requests, account data, admin records, internal agent work or unpublished property records.

### Structured data eligibility

- `Organization`: EGID public identity and verified official contact details only.
- `Service`: approved public service descriptions only.
- `RealEstateListing` / `Place`: only industrial properties whose verification and publication gates both pass.
- `BreadcrumbList`: only for public navigable pages.
- Structured data must agree with visible page content. Demo fixtures, pending assets, unverified prices, inferred utilities and private records must never be emitted as factual listing schema.

### robots and sitemap

- `robots.txt` is a crawler directive, not an authorization boundary. Private routes remain protected by Supabase Auth, server-side authorization and RLS.
- Sitemap contains absolute URLs only from the approved public origin and only indexable public pages.
- Do not publish a placeholder sitemap with invented domain names. Current source review did not find `public/robots.txt` or `public/sitemap.xml`.
- React entry `src/app-entry.html` currently has `noindex, nofollow`; that is appropriate for the current app sub-entry until its public/private routing role is deliberately redesigned.

### Blocking configuration

The canonical production origin/domain and the approved public page inventory are not established by the repository files reviewed. Keep canonical and sitemap generation gated on explicit deployment configuration; never derive production URLs from the GitHub Pages preview URL.

## 6. P1-1 acceptance gates

- [ ] Product owner reviews every **Not found** and **Partial** row and marks it: retain, replace, retire or defer.
- [ ] Every retained legacy feature has a React destination, role matrix, data source and acceptance test.
- [ ] Public and private routes are explicitly classified; no account/admin/private request route is indexable.
- [ ] Approved production canonical origin is configured before absolute canonical/hreflang/sitemap output.
- [ ] Schema.org tests reject unverified and unpublished properties.
- [ ] No routing, HTML entrypoint, legacy feature deletion or database migration occurs as part of this inventory-only baseline.
- [ ] P1-1 source review is followed by browser interaction testing before P1-2 begins.

## 7. Files reviewed

- `index.html` — legacy shell, route renderer, workflow handlers, exports, AI and PWA-related code.
- `App.tsx` — React sections, session handling, service/project/booking flows, admin and brokerage operations.
- `src/app-entry.html` — current React HTML entry; currently `noindex, nofollow`.
- `vite.config.ts` — dual-entry Vite build; legacy root and React app output.
- `UiFoundation.tsx` — language/theme, glossary and configured contact channels.
- `data.ts` — bilingual catalog, sector intelligence, expert and demo property fixtures.
- `frontend/egid-mobile-polish.css` — self-hosted Cairo fonts using `font-display: swap` and mobile shell styling.
- `docs/PROJECT_STRUCTURE_AND_RELEASE_GATES.md` — project security, release and environment constraints.

**No application code, routing, SEO metadata, public sitemap, robots policy, Supabase project, `main`, or EGID1 was changed by this inventory.**

## 8. Product-owner disposition — approved for planning

The product owner approved the following scope decisions to resolve the previously open **Partial / Not found** groups. These decisions define what is in P1/P2/P3; they do not claim that the corresponding functionality is already implemented or browser-tested.

| Feature group | Approved disposition | Engineering boundary |
|---|---|---|
| Public home, sectors, industrial properties and opportunities | **Complete in P1 (React / App.tsx)** | These are the public entry and SEO surface. Only verified, approved properties may be published or represented in Schema.org. |
| Industrial brokerage and deals | **Complete in P1 (React + Supabase)** | Implement real relationships for approved inventory, authorization/mandates, deal workflow, offers/counteroffers and commissions. Do not port legacy local-only deal logic. |
| Projects and lifecycle stages | **P1/P2 integrated scope** | Unify investor-facing 8-stage and internal 13-stage views with service requests, responsible staff, evidence and status in the authoritative data model; no local fixed-list source of truth. |
| Bookings and bank transfers | **Central redesign in P1** | Database-backed slot availability and conflict prevention; transfer references remain pending until manual finance review. |
| Licensing, legal, HR and procurement | **Service-request coverage in P1; complete enterprise modules in P3** | P1 provides service directory/intake/tracking and assignment. Full HR and procurement systems are reserved for Frappe v16 in P3. Licensing/legal requests do not imply a complete case-management suite in P1. |
| AI, notifications and export | **Selective scope in P2 (agent-runtime)** | Internal agents use the controlled runtime and human approval queue. No autonomous sensitive actions, no direct autonomous customer replies, and no browser-side secrets. Notifications/export require explicit authorization, audit and acceptance tests. |
| Legacy CMS and local-only backup/demo mechanisms | **Retire; do not port** | Supabase is the application data authority; Frappe may provide later enterprise governance. A dictionary is not a CMS, and localStorage is not backup or authorization. |

### SEO origin decision

- Use `VITE_SITE_URL` as the explicit deployment environment variable for the public site origin in P1-2.
- Do not hardcode or infer a production domain from the GitHub Pages preview or repository URL.
- If `VITE_SITE_URL` is missing or invalid, canonical URL and absolute sitemap generation must fail closed (omit output / fail the relevant SEO build check); never emit placeholder or guessed absolute URLs.
- Once the approved origin is configured, validate it as an HTTPS origin and generate canonical, hreflang and sitemap URLs only for approved, indexable public routes with actual language equivalents.
- This decision does not itself establish the production domain or mean that SEO metadata has been implemented.

### P1-1 disposition status

The product-scope decision gate for the feature groups above is **resolved**. The source inventory remains a source-level baseline, not proof of parity. P1-1 may be marked complete for planning only after its route-by-route destination/owner/acceptance-test matrix is recorded and the agreed browser smoke/interaction checks are run. P1-2 must not start by silently treating the current partial React surfaces as complete.
