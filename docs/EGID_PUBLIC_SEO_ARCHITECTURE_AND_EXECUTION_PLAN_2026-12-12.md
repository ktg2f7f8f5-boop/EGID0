# EGID — SEO Architecture, Technical Audit & Growth Plan
**Date:** 12 December 2026  
**Scope:** EGID0 working branch only. EGID1 and `main` are excluded.  
**Status:** Audit and implementation blueprint; public production domain is not yet connected.

## 1. Executive decision

Separate the public, indexable EGID website from the authenticated operational application and its demo preview.

- **Public website:** editorial, service, sector, location and verified-opportunity pages. It must be crawlable, render meaningful HTML without requiring client-side JavaScript, and use stable Arabic and English URLs.
- **Operational application:** Frappe v16 + Frappe CRM v16 target architecture. Login, client records, requests, staff workspaces, negotiations, financial records and private documents must not be indexed.
- **Supabase:** transitional/reference source during the controlled migration. Do not create duplicate public pages from unverified or conflicting records.
- **Preview:** GitHub Pages is a demo surface, not the canonical business domain or a production backend. Keep it out of search until a public site and domain are deliberately released.

This is a separation of public acquisition and private operations, not a change to the approved Frappe-first architecture.

## 2. Verified technical findings from this branch

1. Root `index.html` is a large standalone application shell. Its title identifies it as a demo, but it has no clear SEO description, canonical URL, language alternates, Open Graph/Twitter metadata, or visible server-rendered editorial landing content in the initial HTML.
2. Root `index.html` has app-style layout rules (`overflow:hidden`) and is not an editorial multi-page site.
3. `src/app-entry.html` already declares `noindex, nofollow`; keep the authenticated React application non-indexable.
4. No root `robots.txt` or `sitemap.xml` was found in the working branch during this audit.
5. `manifest.webmanifest` describes the demo application; it is not a sitemap or SEO mechanism.
6. The current Frappe implementation is a limited vertical slice, not yet a fully deployed public website. Do not claim live Frappe hosting or live inventory in page copy.
7. Semrush keyword reports were discoverable, but the connected account reported zero remaining API units for keyword reports. No search-volume, keyword-difficulty, traffic, ranking or competitor figures are asserted in this document.

## 3. Immediate indexing safeguard

The current GitHub Pages root is a demonstration application. It must not be mistaken for the final public website. Keep the preview crawlable only as needed to observe its `noindex` directive; do not disallow it in robots.txt, because crawlers need to fetch the page to see the noindex instruction.

Before public launch, remove the preview noindex only from the actual public marketing pages, not from login, admin, customer workspaces, private records, or preview routes.

## 4. Public site information architecture

Build independent, stable pages with human-readable URLs and real HTML content:

- `/ar/` — الرئيسية العربية.
- `/en/` — English home.
- `/ar/about-egid/` and `/en/about-egid/` — identity, operating model and verification policy.
- `/ar/industrial-real-estate/` — industrial real-estate brokerage and verified property journey.
- `/ar/industrial-land/` — industrial land guidance and verified opportunities, only when real inventory is approved.
- `/ar/factories-for-sale/` — factories and industrial facilities, only with verified active inventory.
- `/ar/industrial-zones/10th-of-ramadan/` — 10th of Ramadan industrial zone guide; subsequent city pages follow the approved GIS priority sequence.
- `/ar/services/feasibility-study/` — industrial feasibility and advisory service.
- `/ar/services/industrial-licensing/` — licensing and approvals service.
- `/ar/services/factory-setup/` — engineering, construction and factory setup.
- `/ar/services/production-lines/` — production-line sourcing and project setup.
- `/ar/services/industrial-finance/` — finance coordination and documentation; no promise of financing approval.
- `/ar/sectors/{sector}/` — sector-specific explainers, only where EGID has real expertise and useful material.
- `/ar/knowledge/{article}/` — original guides, checklists and industrial market explainers.

Do not create thin location pages, doorway pages, fake inventory pages, or hundreds of near-duplicate sector pages. Every indexable page must have a distinct user purpose, substantial original information, a responsible editor, a review date and useful internal links.

## 5. Search-intent clusters to validate

These are hypotheses for editorial planning, not measured keyword volumes or guaranteed ranking opportunities:

| Intent cluster | Example Arabic topic | Destination |
|---|---|---|
| Industrial brokerage | وسيط عقاري صناعي في مصر | Industrial brokerage service |
| Industrial land | أراضي صناعية ومواقع للمصانع | Industrial land guide / verified inventory |
| Industrial facilities | مصانع ومنشآت صناعية للبيع | Verified facilities, when available |
| Industrial zones | المناطق الصناعية في العاشر من رمضان | Location guide |
| Factory setup | تأسيس وتجهيز مصنع في مصر | Factory setup service |
| Licensing | إجراءات وتراخيص المصانع في مصر | Licensing guide |
| Feasibility | دراسة جدوى مشروع صناعي | Feasibility service |
| Production lines | خطوط إنتاج وتجهيزات المصانع | Production lines service |
| Investor journey | خطوات إنشاء مشروع صناعي من الفكرة للتشغيل | Lifecycle guide |

English equivalents should be written for English-speaking investors, not mechanically translated word-for-word. Validate actual queries, SERP intent, search volume and competition once keyword research access and the final domain are available.

## 6. On-page SEO requirements

Every public page must have:
- One descriptive, unique `title` and meta description.
- One clear H1 matching the page's actual purpose.
- Logical H2/H3 hierarchy and useful visible body text.
- A stable self-referencing canonical URL on the final domain.
- Correct `lang`, `dir`, and reciprocal `hreflang` links for Arabic/English equivalents, plus `x-default` where appropriate.
- Descriptive image filenames and accurate alt text; modern formats and responsive dimensions.
- Crawlable HTML links (`a href`), not navigation that only works through click handlers.
- Breadcrumbs and links to related services, locations and guides.
- Clear author/editor identity, source references where claims require evidence, publication/update dates, and editorial review.
- Honest contact details, service scope, eligibility and limitations.

No keyword stuffing, fabricated testimonials, fake ratings, fabricated addresses, or unverified claims such as “largest”, “number one”, guaranteed returns, guaranteed permits or guaranteed financing.

## 7. Structured data policy

Use JSON-LD only when the markup exactly reflects visible, verifiable page content:

- `Organization` for the real EGID organization identity and official contact channels.
- `WebSite` for the canonical public website.
- `BreadcrumbList` for visible breadcrumb navigation.
- `Service` for actual EGID services and their real scope.
- `Article` or `BlogPosting` for original editorial material with genuine author/editor and dates.
- `LocalBusiness` only if EGID has a real public-facing location and consistent business details.

Do not invent reviews, aggregate ratings, prices, opening hours, legal registration status, physical offices, or property availability. Property pages must be generated only from verified, approved public records and must be withdrawn or updated when their status changes. Validate all markup with Google's supported testing tools before release.

## 8. Technical SEO and performance acceptance

- Server-render or statically pre-render the initial content of every public page; do not rely on an empty JavaScript app shell for core content.
- Give each meaningful page a stable URL; support direct navigation and HTTP 200/404/301 behavior correctly.
- Publish a generated XML sitemap containing only canonical, indexable, 200-status URLs. Exclude private pages, preview paths, redirects, duplicates and noindex pages.
- Publish robots.txt that permits crawling of public pages while protecting crawl budget; never use robots.txt as the only privacy control.
- Ensure canonical, sitemap, redirects, language alternates and internal links agree.
- HTTPS, one preferred hostname, redirect variants consistently, and avoid redirect chains.
- Optimize Core Web Vitals: LCP, INP and CLS; compress images, lazy-load below-the-fold media, minimize blocking JS/CSS, cache static assets and avoid layout shifts.
- Accessibility: semantic HTML, keyboard navigation, contrast, accessible labels and correct language/direction.
- Keep app login, admin, client records, private files, payment/voice workflows and preview routes noindex; enforce authorization server-side independently of SEO directives.
- Add automated tests for metadata uniqueness, canonical correctness, hreflang reciprocity, sitemap validity, robots rules, broken links, structured-data JSON validity and private-route noindex.

## 9. Frappe integration boundary

Frappe v16 Website should own public content workflows once the public site is hosted there or connected through a documented publishing layer:

- CMS pages and articles: editorial draft → review → approved → published → updated/archived.
- Service and location pages: approved templates with per-page metadata, canonical URL, language relation, author/editor, revision history and publication state.
- Public industrial assets: publish only the verified/public projection; never expose private due diligence, owner identity, contact details, internal notes, negotiations, payment status or private documents.
- Structured data and sitemap generation must use the same publication eligibility rules as the public page renderer.
- Public contact forms should create Frappe CRM Lead/Contact and the correct EGID request record through server-side APIs, with consent evidence and anti-spam controls.
- Frappe CRM remains operational; public SEO pages must not expose CRM records or private customer data.

Supabase records may feed the migration only through a reviewed, one-way, read-only transition process. No dual writes and no automatic publication of legacy rows.

## 10. Measurement and authority building

After the canonical domain is approved and connected:
1. Verify domain ownership in Google Search Console and Bing Webmaster Tools.
2. Submit the canonical sitemap and inspect index coverage, crawl errors, canonical selection and mobile rendering.
3. Add privacy-respecting analytics and event measurement for qualified enquiries, not just page views.
4. Maintain a query/page dashboard: impressions, clicks, CTR, average position, indexed URLs, qualified leads and conversion rate by language, service and location.
5. Build authority through original industrial guides, accurate regulatory explainers reviewed by qualified professionals, real project case studies with permission, credible partner references and legitimate industry associations.
6. Earn relevant editorial links; do not buy bulk links, automate spam comments or exchange manipulative anchor links.
7. Review content quarterly and remove or consolidate pages that no longer serve a distinct user need.

## 11. Release gates and dependencies

Do not claim production SEO readiness until all are true:
- Final domain and preferred hostname approved by the owner.
- Public marketing pages separated from demo and authenticated application.
- Public Frappe hosting/runtime and database are actually provisioned and tested, or a documented static publishing path is approved.
- Arabic and English content is reviewed and complete.
- Verified business identity, contact information and service claims are approved.
- Sitemap, robots, canonical, hreflang, structured data and redirects pass automated checks.
- Core Web Vitals and accessibility have been measured on real pages/devices.
- Search Console and Bing ownership are verified and sitemap submitted.
- Supabase-to-Frappe migration and data publication boundaries are enforced.

## 12. Current blockers and next engineering sequence

1. Keep the demo and app shell out of search.
2. Build the public marketing website as a separate page set with server/static-rendered content.
3. Implement a Frappe Website/CMS publishing model and approval workflow.
4. Connect CRM forms to Frappe with consent capture and spam protection.
5. Reconcile public asset projections and publication revocation.
6. Add metadata/sitemap/structured data generation and CI validation.
7. Connect the approved domain through Cloudflare only after explicit domain/DNS approval; Cloudflare is an edge/DNS layer, not the Frappe system of record.
8. Re-run keyword research and competitor analysis after Semrush quota is restored or an approved alternative data source is connected.

**Important:** This document records findings and requirements. It does not assert that a production website, public Frappe server, domain, analytics property, or Search Console property has been created or connected.
