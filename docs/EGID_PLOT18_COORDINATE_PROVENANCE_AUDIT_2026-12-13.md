# EGID Plot 18 — Coordinate Provenance and GIS Readiness Audit
Date: 2026-12-13
Status: Internal technical audit; **not a cadastral approval or publication authorization**.

## Executive finding

Plot 18 (AST-18) has a usable **reference pin** in the frozen v29/v30 reference artifacts, and four candidate boundary vertices were recorded from the AutoCAD plan in prior project material. The information is sufficient to prepare a controlled Frappe asset draft and to test the map pipeline, but it is **not sufficient to publish a cadastral polygon**. A live browser inspection resolved the Google short URL and exposed its exact coordinate pin; it is unnamed in Google Maps. An Apple Maps navigation URL can be generated for that same reference coordinate.

Frappe remains the business-data source of truth. PostGIS is a spatial capability only. No database rows, extension ownership, security policies, or live asset records were changed by this audit.

## Plot identity found in the frozen reference

- Asset code: `AST-18`
- Display identity: Plot 18 — East Al-Robiki (Developers) / قطعة أرض رقم 18 — شرق الروبيكي (مطورين)
- City/governorate: 10th of Ramadan, Al-Sharqia, Egypt
- Sector: Food Industries
- Recorded area: 2,180.95 m²
- Recorded buildable ratio: 65%
- Recorded power: 300 kVA
- Recorded readiness/type: serviced land ready to build
- Allocation / survey document status in the reference: under verification

These commercial and technical attributes are reference-artifact data, not independently verified title, allocation, utility, or planning facts.

## Coordinate evidence and conflicts

### Geographic reference pins

The frozen v29 artifact's `v19-map` section stores:

- WGS84 latitude: `30.2045033`
- WGS84 longitude: `31.7492350`
- Source note: user-selected Google Maps reference pin; corners are not drawn.

The later v30 reference artifact's `PLOT18` object stores:

- WGS84 latitude: `30.2045494`
- WGS84 longitude: `31.7491197`
- Plus Code: `6P3X+RJ9`
- Area: `2,180.95 m²`

The original Google short URL was opened in a live browser and resolved to:

- Exact WGS84 pin: **30.2045514, 31.7491324** (approximately 30.204551, 31.749132 at six decimals).
- DMS: 30°12'16.4\"N, 31°44'56.9\"E.
- Plus Code: **6P3X+RMC**, locality 10th of Ramadan City 1, Egypt.
- Google Maps shows a coordinate-only pin, not a named industrial plot or business.
- The v30 point (30.2045494, 31.7491197; Plus Code 6P3X+RJ9) is approximately **1.24 m** from the resolved Google pin and is the closest stored reference.
- The older v19 point (30.2045033, 31.7492350) is approximately **11.22 m** from the resolved Google pin and should be treated as a stale/less precise reference unless the survey evidence explains the offset.

Links:
- User-supplied short link: `https://maps.app.goo.gl/H2cSUKrJHyFkRFi46?g_st=ic`
- Resolved Google Maps place URL: `https://www.google.com/maps/place/30%C2%B012'16.4%22N+31%C2%B044'56.9%22E/@30.2045514,31.7465575,17z/data=!3m1!4b1!4m4!3m3!8m2!3d30.2045514!4d31.7491324?entry=ttu`
- Apple Maps navigation link generated for the same pin: `https://maps.apple.com/?ll=30.2045514,31.7491324&q=AST-18%20reference%20pin`

The Apple Maps URL is a generated navigation link, not an independently supplied Apple Maps source. All map links point to a **reference pin**, not a verified parcel boundary.

### Candidate AutoCAD boundary vertices

The previously extracted four vertices are:

| Vertex | Easting | Northing |
|---|---:|---:|
| P1 | 8007.104 | 3081.595 |
| P2 | 8041.712 | 3033.151 |
| P3 | 8071.001 | 3054.801 |
| P4 | 8036.296 | 3103.808 |

The recorded values are local drawing/survey coordinates, not WGS84 latitude/longitude. Their CRS, datum, units, axis order, origin, rotation, and control-point relationship remain unconfirmed.

Assuming (only for this arithmetic check) that the values are metres and the vertices are in perimeter order P1→P2→P3→P4, the shoelace area is approximately **2,184.83 m²** and the side lengths are approximately **59.54 m, 36.42 m, 60.05 m, and 36.68 m**. The calculated area is 3.88 m² (about 0.18%) above the recorded 2,180.95 m². This is a useful consistency signal, not proof of the units, vertex order, survey accuracy, or legal boundary.

## Coordinate conversion audit

The v30 reference artifact contains a helper named `calibrateNucaPoint` that offsets from a single anchor and divides coordinate deltas by fixed constants (96,100 and 110,850). This is not a valid general NUCA/UTM-to-WGS84 coordinate transformation: it does not identify a projection, datum, zone, false origin, rotation, or a validated transformation grid. It must not be used to convert the four local CAD vertices or any arbitrary Easting/Northing input.

The safe implementation rule is:

1. Preserve original CAD coordinates and their source unchanged.
2. Require the drawing CRS / survey control metadata before transformation.
3. Transform with a recognized geospatial library and a named source CRS and target CRS (WGS84 / EPSG:4326), recording the transformation pipeline and residuals.
4. Compare the transformed polygon centroid with the independent map pin; record the measured offset.
5. Keep the polygon in review until a qualified survey/document reviewer approves it.

## Frappe / PostGIS integration decision

- Frappe owns the asset record, publication state, coordinate provenance, review decision, and audit trail.
- PostGIS may store/query approved point and polygon geometry and spatial indexes; it must not become a second business-data source of truth.
- The customer portal map PR (#78) deliberately displays only assets with verified coordinates, verified asset status, and published status.
- AST-18 must therefore remain absent from the customer-facing published map until its coordinate evidence is reconciled and an authorized reviewer approves it.
- A draft/internal map may display the two candidate pins and candidate boundary in distinct review styling, provided every geometry is clearly marked provisional and never represented as a legal boundary.
- The live Supabase audit found PostGIS 3.3.7 installed and operational, but the spatial table had three rows with no non-null locations. System-owned `spatial_ref_sys` and `st_estimatedextent` security findings remain unresolved. No automatic security remediation was performed.

## Required completion gates

- [x] Resolve the original Google short link and record its exact destination coordinate and Plus Code.
- [ ] Obtain the original DWG/DXF (or an authoritative survey export) and confirm drawing units and CRS.
- [ ] Confirm whether P1–P4 are the four parcel corners and confirm their order.
- [x] Quantify the offsets between the Google pin and the v19/v30 reference pins; v30 is approximately 1.24 m from Google, while v19 is approximately 11.22 m away. Final selection still depends on survey control.
- [ ] Run a proper CRS transformation and compare the resulting polygon centroid with the reference pin.
- [ ] Create/update AST-18 in Frappe as an internal draft with provenance, not as published/verified data.
- [ ] Obtain authorized coordinate/boundary review before changing coordinate status to Verified.
- [ ] Re-run PostGIS security review with the database owner/Supabase Support before enabling client access to affected system-owned objects.
- [ ] After approval, persist point and polygon geometry in the spatial layer and verify map rendering through the Frappe API.

## Change-control note

The frozen v29 reference file was not edited. EGID1 was not accessed or modified. This document does not apply SQL, create a live asset, publish AST-18, or authorize the candidate boundary for legal or commercial use.
