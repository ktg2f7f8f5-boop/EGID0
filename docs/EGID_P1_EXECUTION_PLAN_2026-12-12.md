> **Architecture precedence update — 2026-12-12:** This plan was written as a React/Vite public-route and SEO delivery track. Accepted ADR-002 now defines Frappe v16 Desk/Portal as the primary application and operating shell, with React reserved for approved specialist surfaces. Treat the React route/SEO tasks below as preview/public-surface work only; they do not authorize a second admin system, duplicate business rules, or Supabase as the long-term target source of truth. Existing Supabase-backed preview functions remain transitional until domain-by-domain cutover acceptance.

# EGID P1 — Unified React Application and Public SEO Delivery Plan

**Branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Baseline commit:** `6cd171fc05168b3ad9f139e7bd43b3276583ef4f`  
**Status:** P1 started; implementation is isolated from the published legacy preview until acceptance.

## 1. Verified starting state

- `App.tsx` is a 1,401-line React component with ten registered sections: overview, sectors, experts, properties, services, requests, projects, bookings, dictionary, and admin.
- `main.tsx` mounts the React application at `#root`.
- The root `index.html` is an 896 KB standalone legacy HTML application. It has no `#root` element and does not load `main.tsx`.
- `docs/EGID_REACT_FRONTEND_ROUTE_PARITY_AUDIT_2026-12-12.md` and `docs/EGID_PREVIEW_PUBLISHING.md` confirm that GitHub Pages currently publishes the legacy root HTML; the React app is separately built/tested and is not yet the published entrypoint.
- `vite.config.ts` uses relative asset URLs (`base: './'`). `package.json` currently builds TypeScript and the Vite root entry; it does not define a public SEO pre-render stage.
- The route parity test checks section registry and access boundaries, but is not browser-level navigation or interaction acceptance.

## 2. Non-negotiable boundaries

1. Work only on `EGID-UNIFIED-FRAPPE-CORE`.
2. Do not modify `main`, EGID1, or production infrastructure.
3. Do not apply Supabase migrations or alter live Supabase settings.
4. Do not add a second operational database or a new dependency without approval.
5. Keep the current published preview intact until the React route, bilingual, responsive, accessibility, and interaction gates pass.
6. Only synthetic data may be used. Never publish demo property records as real inventory.
7. Public property schema is emitted only for records that are server-confirmed as verified and approved for publication. If no such records are available at build time, publish no `RealEstateListing` entities and show an explicit no-approved-listings state.
8. `robots.txt` is crawl guidance only. Authentication, server authorization, and RLS remain the only protection for private data.

## 3. Delivery sequence

### P1-A — React application shell and route foundation
- Preserve the current visual identity and ten-section registry.
- Introduce typed route definitions for public pages and the authenticated application surface.
- Keep admin out of guest/public routes; enforce access at the backend, not by navigation filtering alone.
- Preserve Arabic RTL, English LTR, persistent language preference, dark/light theme, and iOS safe-area behavior.
- Do not replace the published root preview in this subphase.

### P1-B — Public bilingual SEO pages
- Public route families: home, sectors, industrial properties, and services.
- Arabic routes under `/ar/`; English routes under `/en/`.
- Emit clean directory URLs with canonical URLs, reciprocal `hreflang` values (`ar-EG`, `en`, `x-default`), unique titles/descriptions, and breadcrumbs.
- Render public content into static HTML at build time; do not rely on client-side JavaScript for the primary indexed content.
- Keep account, admin, requests, projects, bookings, and other private surfaces outside the public page manifest.

### P1-C — Structured data and crawl files
- `Organization` for EGID identity.
- `Service` for public service pages.
- `BreadcrumbList` for nested public routes.
- `Place` / `RealEstateListing` only for individually verified and publication-approved property records.
- Generate `robots.txt` and `sitemap.xml` from the same public route manifest.
- Never put private URLs, query parameters, account routes, or unpublished property records into the sitemap.

### P1-D — Quality and performance
- Add automated tests for route parity, canonical/hreflang reciprocity, JSON-LD validity, robots/sitemap exclusions, and the no-unverified-property rule.
- Run Lighthouse SEO, Performance, and Accessibility against the public routes.
- Targets: SEO >=95 and LCP <=2.5s under the agreed Lighthouse test profile; record the profile and environment with the result.
- Review lazy loading, Cairo font loading (`font-display: swap`), image dimensions/formats, layout shift, and mobile safe areas.

### P1-E — Publication decision
- Keep the legacy preview published until all P1-A through P1-D acceptance evidence is attached.
- Only then propose switching the Pages entrypoint. This requires a separate explicit release decision and a fresh Pages/live-browser verification.
- No merge to `main` is implied by P1 completion.

## 4. Required evidence for each implementation commit

- Exact changed paths and commit SHA.
- Focused tests, full test suite, TypeScript/Vite build, and CI run links.
- Rendered HTML inspection for every public route.
- Verification that public routes contain no private or demo business records.
- Explicit confirmation that `main`, EGID1, and production Supabase were untouched.

## 5. Current decision

P1 begins with a verified route/publication architecture. The first implementation must not silently convert the 896 KB legacy HTML preview into the React entrypoint. React and public SEO pages are developed and validated in parallel while the existing public preview remains stable.
