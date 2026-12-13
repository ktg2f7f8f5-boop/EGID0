# EGID customer guidance and navigation slice

**Target:** V16 UI shell on the Frappe-first EGID platform.  
**Branch:** `feat/customer-guided-assistant-navigation-2026-12-13`

## Delivered in this slice

- Adds a bilingual, read-only customer guidance surface to the existing V16 shell.
- Loads after the existing internal assistant and preserves its staff-only entry point as `EGIDInternalAssistant.open()` / `EGIDGPTAssistant.openInternal()`.
- Covers the 13 project stages, 5 optional extensions, 15 service domains and 7 operating workflows in a searchable local guide.
- Adds contextual search, quick routes, section browsing and direct navigation through the existing `go()` router.
- Routes requests to existing V16 sections; role restrictions remain enforced by the existing `canSee()` guard.
- Adds a service-worker cache version bump so older app-shell caches do not hide the new guide.

## Safety and data rules

- The customer guide is explanatory and navigational only. It does not access private account records, submit requests, create records, approve content, publish assets or confirm service availability.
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

- Added static regression tests for assistant separation, content coverage, navigation, read-only behavior and service-worker cache invalidation.
- CI must pass before merge. Browser acceptance on iPhone, tablet and desktop remains required before release.
