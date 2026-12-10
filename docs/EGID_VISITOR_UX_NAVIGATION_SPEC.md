# EGID — Visitor Experience, Navigation & UI Quality Specification

**Track:** `codex/egid-core-frappe-mariadb`  
**Status:** UX implementation baseline; acceptance testing pending.  
**Scope:** React/Vite visitor and customer shell, independent of the Frappe Desk UI.

## 1. Product experience principles

1. EGID is a guided industrial-project lifecycle service, not an open classified-listing marketplace.
2. Every public page must answer: what is this service, who is it for, what is the next safe action, and whether information is verified.
3. Keep the first screen calm and useful. Do not force sign-in before browsing public information.
4. Use progressive disclosure: show the decision-critical summary first; place documents, detailed requirements and workflow history deeper in the relevant record.
5. Distinguish demo data, verified information, pending review and unavailable information. Never turn missing values into invented facts.
6. All primary journeys must work in Arabic RTL and English LTR, in light and dark themes, without changing business meaning.
7. The visitor shell must remain independent from Frappe Desk. The React PWA is the user-facing product.

## 2. Visitor lifecycle and conversion flow

### Stage A — Discover (anonymous visitor)
- Entry points: home/overview, industrial sectors, approved experts, verified industrial properties and service catalogue.
- Show the EGID identity and the promise: **من الفرصة إلى التشغيل — منظومة واحدة**.
- Offer clear next actions: explore a sector, inspect a verified property, understand a service, or request a guided callback.
- Do not expose private client records, internal queues, unpublished property records or admin navigation as public content.
- Label synthetic content as demo content in every relevant card and detail view.

### Stage B — Understand and qualify
- Sector page explains the value chain and adjacent services without implying a confirmed market opportunity.
- Property detail prioritizes location, asset type, area, transaction intent, verification state, licensing state and the next diligence step.
- Service detail explains scope, required inputs, responsibility boundaries, indicative timing only when configured, and what EGID reviews.
- Expert detail shows approval status, specialty and relevant experience; only approved providers are publicly discoverable.
- Add a short, structured enquiry entry point. Avoid long unstructured forms at first contact.

### Stage C — Convert to a request
- A visitor may browse without an account.
- When the visitor requests a service, consultation, viewing or project workspace, explain why identity is required before opening authentication.
- Preserve the visitor's intended action and safe form draft through sign-in/sign-up.
- On successful authentication, return to the exact intended workflow, not the generic dashboard.
- If backend/auth is unavailable, show a truthful retry/contact state. Never show a false success.

### Stage D — Customer workspace
- Main navigation: Overview, Industrial Properties, Projects, Services, Requests, Consultations/Bookings, Messages and Documents (as modules are enabled).
- A project record is the organizing context: phases, tasks, assigned responsibility, dates, costs, documents and decisions.
- Status and next action must be visible near the top of every workflow page.
- Customers see only records permitted by server-side ownership and organization scope.

### Stage E — EGID operations
- Separate protected operations navigation: intake queues, property verification, expert approvals, service assignment, project oversight, consultation administration, finance/commission review and audit.
- Every privileged action records actor, timestamp, target, previous/new state where appropriate, and reason.
- Do not rely on hidden buttons as security; enforce permissions on the Frappe server.

## 3. Navigation information architecture

### Public navigation
1. الرئيسية
2. القطاعات الصناعية
3. العقارات الصناعية المعتمدة
4. الخدمات
5. الخبراء المعتمدون
6. كيف تعمل المنظومة
7. تواصل معنا

### Signed-in customer navigation
1. لوحة المتابعة
2. ملفاتي ومشروعاتي
3. العقارات والطلبات العقارية
4. طلبات الخدمات
5. الاستشارات والحجوزات
6. الرسائل والإشعارات
7. المستندات
8. الملف الشخصي والإعدادات

### EGID operations navigation
1. مركز العمليات
2. مراجعة العقارات والنشر
3. العملاء والمؤسسات
4. الخبراء ومقدمو الخدمات
5. الطلبات والتكليفات
6. المشروعات ومراحل التنفيذ
7. الاستشارات والحجوزات
8. الاتفاقيات والتفاوض
9. العمولات والتسويات
10. التقارير وسجل التدقيق
11. إعدادات المنصة والقواميس

Public, customer and operations menus are separate role-aware compositions. Do not present all links to all visitors. A route must check authorization server-side even if the menu item is not rendered.

## 4. Navigation behavior and preferences

The UI foundation now provides persisted, device-local preferences:
- Compact navigation density.
- Show/hide section labels (icons remain keyboard/screen-reader labelled).
- Remember the last safe visitor/customer section.
- Reduce non-essential motion.
- Restore defaults.

Preference key: `egid0-navigation-prefs`. Last safe section key: `egid0-last-section`. Preferences are presentation-only and must never grant access or change server authorization.

Behavior requirements:
- Desktop/tablet: persistent sidebar with clear selected state and a breadcrumb in the top bar.
- iPhone: short primary navigation with horizontal overflow for secondary destinations; no clipped controls and no overlap with safe-area insets.
- Preserve browser back/forward behavior for route transitions when the router is introduced.
- Escape closes transient panels; focus remains visible; active page is programmatically identified.
- Keep navigation labels stable across language changes; use translation keys, not translated labels as route identifiers.
- Do not restore a protected operations route as the initial public route.
- If a previously visited route is no longer available, fall back to the safe overview and explain why.

## 5. Screen composition and visual system

- Brand: deep industrial navy, restrained warm metallic accent, neutral surfaces; avoid excessive gradients, badges or decorative motion.
- Use one clear page title, one concise purpose statement, and one dominant primary action.
- Cards should have consistent spacing, borders, corner radii and status treatment.
- Use tables for dense operational data; use cards for discovery and mobile scanning.
- Keep status labels explicit: Draft, Under Review, Verified, Published, Paused, Closed, Not Available.
- Empty states explain what belongs here and the next action.
- Loading states use skeletons or a short inline progress indicator; never leave the visitor indefinitely on a welcome/loading screen.
- Error states include retry and a safe exit path.
- Avoid fake contact details, fake booking availability, fake payment confirmation or invented listing attributes.

## 6. Responsive and accessibility requirements

- Test widths: 320, 375, 390, 430, 768, 1024 and 1440 CSS pixels.
- iOS safe areas: top and bottom insets; no fixed dock covering form buttons or content.
- Minimum touch target: 44 × 44 CSS pixels for primary interactive controls.
- Keyboard: logical focus order, visible focus ring, Escape dismissal for transient overlays.
- Screen readers: meaningful button labels, landmark navigation, heading hierarchy, field labels and status announcements.
- Color contrast target: WCAG 2.2 AA for body text and controls.
- Respect reduced-motion preference at OS level in addition to the user setting.
- RTL/LTR: use logical CSS properties and verify icons/arrows, breadcrumbs, forms, drawers and tables in both directions.

## 7. Performance and reliability budgets

These are release targets, not claims of current measured performance:
- First meaningful content should appear before any non-essential network call completes.
- No blocking authentication request may prevent public browsing.
- Target Core Web Vitals at the 75th percentile: LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 on supported mobile devices.
- Lazy-load below-the-fold media and defer non-critical modules.
- Avoid loading admin-only code/data for anonymous visitors.
- Every async request needs timeout/error handling, cancellation on unmount and a visible recovery state.
- Cache only public, non-sensitive content. Never place tokens, private customer records or credentials in local storage.
- Demo mode must be read-only for server-side actions; local drafts must be labelled as local preview data.

## 8. Backend contract and Frappe integration order

Do not connect UI forms directly to arbitrary DocType REST endpoints. Use a typed service layer and explicit whitelisted methods:
1. Public catalogue read: approved service, published property, approved expert and sector content.
2. Identity/session and user profile.
3. Customer-owned organization, project and request reads.
4. Create service request, consultation request and property enquiry.
5. Project phases/tasks and assigned responsibility.
6. Messages/notifications and document metadata.
7. Operations queues and privileged transitions.
8. Agreement, negotiation, commission and finance workflows.

Every endpoint must validate role, ownership/organization scope, permitted transition, input schema and audit requirements on the server. UI visibility is not authorization.

## 9. Acceptance test matrix

| Area | Acceptance condition |
|---|---|
| Anonymous entry | Public overview renders without waiting for authentication |
| Public discovery | Only approved/published records are discoverable |
| Conversion | Intended request survives sign-in and resumes at the correct step |
| Navigation | Selected state, breadcrumbs and back navigation remain coherent |
| Mobile | No horizontal page overflow, clipped menus or safe-area collisions |
| Preferences | Density, labels, last safe page and reduced motion persist locally |
| RTL/LTR | All layouts and directional controls remain correct in Arabic and English |
| Themes | Light/dark contrast and form controls remain legible |
| Loading/errors | Every remote operation has bounded loading and recoverable error states |
| Authorization | Direct URL/API access is denied without server permission |
| Privacy | Anonymous users cannot read customer or operations records |
| Demo separation | Synthetic data is visibly labelled and cannot trigger real transactions |
| Accessibility | Keyboard and screen-reader checks pass; focus is visible |
| Performance | Core Web Vitals targets are measured on representative mobile devices |

## 10. Current implementation status

Implemented in this branch:
- Navigation preference panel in the existing global UI foundation.
- Device-local persistence for compact navigation, labels, last-page preference and reduced motion.
- Restore-defaults action.
- Safe visitor last-section restore/persistence, restricted to the public preview section allowlist.
- Responsive styles for the preference panel and reduced-motion mode.

Not yet verified:
- Browser/iPhone visual QA.
- End-to-end route history and deep links.
- Actual Frappe API integration.
- Live ownership/organization isolation.
- Automated accessibility and performance measurements.

No production readiness or measured performance claim is made by this specification.
