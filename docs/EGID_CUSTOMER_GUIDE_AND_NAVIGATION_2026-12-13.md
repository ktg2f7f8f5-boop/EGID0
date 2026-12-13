# EGID customer guidance and navigation slice

**Target:** V16 UI shell on the Frappe-first EGID platform.  
**Branch:** `feat/customer-guide-nav-rc7-20261213`

## Delivered in this slice

- Adds a bilingual, read-only customer guidance surface to the existing V16 shell.
- Loads after the existing internal assistant and preserves its staff-only entry point as `EGIDInternalAssistant.open()` / `EGIDGPTAssistant.openInternal()`.
- Provides a searchable local guide across 13 project stages, 5 optional extensions, 15 service domains and 7 operating workflows.
- When Frappe is connected, hydrates the full reference catalog (project stages, optional stages, service categories, portal sections and workflows) plus the published service catalog through read-only public endpoints. It displays reference/draft status separately from published availability and shows detailed stage tasks, documents and completion gates.
- Adds contextual search, quick routes, section browsing and direct navigation through the existing `go()` router.
- Routes requests to existing V16 sections; role restrictions remain enforced by the existing `canSee()` guard.
- Adds a service-worker cache version bump so older app-shell caches do not hide the new guide.
- Ports the strongest V29 navigation behaviors additively: breadcrumb drill-down, duplicate-route suppression, stale-page removal on rerender, and bidirectional RTL/LTR swipe history.
- Consolidates swipe handling into one pointer-event listener; form controls, buttons, maps and data tables are excluded from gestures to avoid interaction conflicts.
- Keeps the existing V16 route/history and role checks; no second router or duplicate touch/pointer handlers.

## Safety and data rules

- The customer guide is explanatory and navigational only. It reads only public reference/catalog endpoints; it does not access private account records, submit requests, create records, approve content, publish assets or confirm service availability.
- If the Frappe backend is not configured, it falls back to the local section index and explicitly reports that the full catalog is not connected.
- It explicitly distinguishes guidance from published service and opportunity state.
- Map links remain reference locations; parcel dimensions remain unavailable as approved measurements until the existing CAD calibration and boundary-review gates are satisfied.
- The internal AI assistant remains staff/reviewer-only. GPT/Gemini server-backed workflows are not changed by this slice.
- No React, Supabase, EGID1 or production database changes.

## Navigation integration

- The guide uses the existing V16 route/history mechanism rather than creating a parallel router.
- It does not bypass role-based route visibility.
- It closes the guide sheet after route selection and respects Arabic/English locale.
- Responsive layout is sized for the existing mobile sheet and safe-area shell.

## Validation

- Added static regression tests for assistant separation, content coverage, navigation, read-only behavior, V29 navigation parity and service-worker cache invalidation.
- CI must pass before merge. Browser acceptance on iPhone, tablet and desktop remains required before release.


## V29 reference review and selective adoption

The frozen `EGID3_index_v29_single.html` was reviewed as a navigation/interaction reference only. The following safe patterns are adapted to V16:
- Prevent consecutive duplicate history entries when the active route and argument are unchanged.
- Remove the stale page before a non-push rerender to avoid transient duplicate IDs.
- Add a compact drill-down breadcrumb with Back and Home actions.
- Support bidirectional RTL/LTR swipe navigation using one pointer-event listener, with visual drag feedback and explicit exclusions for form controls, buttons, maps and data tables.

The following V29 behaviors are deliberately not copied:
- The separate pointer-edge and touch swipe handlers together; V16 uses one consolidated handler to avoid duplicate gesture execution.
- Browser-local account, finance, vault or operational data as a replacement for Frappe persistence and authorization.
- Example commission, VAT, property-area or legal/authority claims as live EGID policy.
- The single-anchor coordinate conversion and unverified Plot 18 geometry. V16 server-side multi-control-point calibration and independent boundary review remain authoritative.
- Any role or approval bypass. V16 `canSee()`, Frappe permissions and human approval gates remain in force.


## Release gate
This is a review branch, not a live deployment. Merge is blocked until both the static suite and disposable Frappe v16/MariaDB runtime suite pass, followed by browser acceptance for iPhone, tablet and desktop. The existing production deployment and EGID1 remain untouched.
