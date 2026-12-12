# EGID Industrial Maps & Coordinate Review

Date: 2026-12-12
Branch: EGID-UNIFIED-FRAPPE-CORE

## Decision

The industrial map is a presentation and navigation surface over EGID's verified asset records. It is not an independent property database, a cadastral survey, or a legal boundary authority.

Frappe remains the system of record. No React map stack or parallel browser-side asset store is introduced.

## Coordinate evidence lifecycle

1. An authenticated submitter may provide latitude, longitude, a supported source, and a Google Maps share link.
2. Latitude and longitude must be supplied together and must be finite values within geographic bounds.
3. New submissions are marked Submitted; they cannot set themselves to Verified.
4. Only System Manager or EGID Verification Officer may verify or reject coordinates through the dedicated Frappe API.
5. The reviewer may correct the coordinates and must have a supported source; reviewer identity and timestamp are recorded.
6. The public asset projection exposes coordinates only when coordinate_status is Verified.
7. The map renders only records returned by the published-asset API with valid coordinates. Static preview pins are suppressed.

## Map presentation

- Responsive map container for mobile, tablet, desktop, and landscape.
- Satellite and street basemaps, accessible controls, scale control, and resize handling.
- Map markers use safe DOM text for popups; record data is not injected as HTML.
- The offline shell caches the map presentation assets.
- When Frappe is not configured, or no approved coordinate is available, the interface shows an explicit unavailable/empty state rather than invented locations.

## Current geographic coverage

The schema and review path now support point coordinates. It does not yet contain polygon boundaries, parcel corners, CAD imports, PostGIS geometry, or official industrial-zone boundaries.

Priority rollout remains:
1. 10th of Ramadan
2. Badr
3. New Cairo
4. Obour
5. Sadat
6. Borg El Arab

The hierarchy remains governorate → city → industrial zone → block → plot. Populate it only from approved source files, official references, or reviewed field evidence.

## Acceptance criteria

- Coordinates are finite and range-checked on server and DocType validation.
- A submitter cannot self-verify coordinates.
- Unverified coordinates are removed from the public API projection.
- Review controls are shown only to accounts with the Frappe review_assets capability.
- The map never uses static sample coordinates as public asset locations.
- Live map markers come from published Frappe records only.
- Static preview discloses that it is not connected to Frappe.

## Deployment boundary

Changes are made only on EGID-UNIFIED-FRAPPE-CORE in EGID0. GitHub Pages is a static preview; live map data requires a configured same-origin Frappe base path and an available backend. EGID1 and production are not changed.