# AST-18 Controlled Frappe Draft Import Runbook

Date: 2026-12-13

## Purpose

Create one internal Frappe record for Plot 18 using the available Google Maps reference pin and the frozen v29/v30 evidence. This is a controlled draft import, not a cadastral approval, public listing, title check, or polygon import.

## Preconditions

1. Merge the AST-18 draft-registration change after static and Frappe v16 + MariaDB runtime checks pass.
2. Deploy the matching EGID Core app version to the intended Frappe site and run the normal Frappe migration.
3. Sign in as a System Manager or EGID Verification Officer.
4. Confirm that the site is the EGID0/Frappe environment, not EGID1.

## Execute

Call the whitelisted POST method:

`egid_core.api.v1.assets.create_plot18_reference_draft`

The method is reviewer-only and idempotent. It creates AST-18 once, then returns the existing record on subsequent calls.

Example using an authenticated Frappe session:

```javascript
frappe.call({
  method: "egid_core.api.v1.assets.create_plot18_reference_draft",
  type: "POST",
  callback: (response) => console.log(response.message)
});
```

The action must be run by an authorized reviewer from the authenticated Frappe Desk session. Do not expose this action to guest users or customer portal roles.

## Imported reference data

- EGID reference code: AST-18
- Asset type: Industrial Land
- Location: East Al-Robiki (Developers), 10th of Ramadan, Al-Sharqia, Egypt
- Recorded area: 2,180.95 m²
- Sector noted in the frozen reference: Food Industries
- Google reference pin: 30.2045514, 31.7491324 (WGS84)
- Original Google share URL: https://maps.app.goo.gl/H2cSUKrJHyFkRFi46?g_st=ic

## Mandatory initial state

The created record must remain:

- Coordinate status: `Submitted`
- Verification status: `Pending Review`
- Publication status: `Unpublished`
- Licence status: `under_review`

The Google pin is a reference location only. The record must not appear on the customer-facing published map while it remains unverified and unpublished.

## Boundary evidence still required

The four candidate AutoCAD vertices are local drawing coordinates:

| Vertex | Easting | Northing |
|---|---:|---:|
| P1 | 8007.104 | 3081.595 |
| P2 | 8041.712 | 3033.151 |
| P3 | 8071.001 | 3054.801 |
| P4 | 8036.296 | 3103.808 |

The source CRS, datum, units, axis order, origin, rotation and survey control relationship are unknown. Do not transform these values or create a polygon until the authoritative DWG/DXF or survey export and its CRS metadata are obtained. The approximate shoelace area of 2,184.83 m² is conditional on metre units and perimeter order; it is not a survey certification.

The v30 pin (30.2045494, 31.7491197) is approximately 1.24 m from the resolved Google pin. The older v19 pin (30.2045033, 31.7492350) is approximately 11.22 m away. Retain both as provenance; do not silently overwrite them.

## Completion checks

After execution, verify the returned Frappe record in Desk:

1. Reference code AST-18 is unique.
2. Coordinates match the Google reference pin.
3. Coordinate status is Submitted.
4. Verification status is Pending Review.
5. Publication status is Unpublished.
6. Internal notes preserve the conflicting pins and unconfirmed CAD CRS.
7. No customer-facing marker is returned by `list_published`.

Do not approve or publish until an authorized reviewer reconciles the coordinate sources and receives the authoritative survey evidence. PostGIS security remediation remains a separate database-owner/Supabase Support task; this draft import does not require PostGIS writes.


## CAD measurement and calibration workflow

The EGID Industrial Asset record now includes a controlled CAD evidence section:

- Original CAD attachment and raw uncalibrated vertices.
- Source CRS, drawing units and target projected CRS.
- Survey control point pairs.
- 2D affine least-squares parameters.
- Control-point count, RMS residual and maximum residual.
- Transformed projected vertices, calculated area and perimeter.
- Separate calibration and parcel-boundary review statuses.

### AST-18 raw vertices

The four points are stored as source drawing coordinates only:

```json
[
  {"id":"P1","x":8007.104,"y":3081.595},
  {"id":"P2","x":8041.712,"y":3033.151},
  {"id":"P3","x":8071.001,"y":3054.801},
  {"id":"P4","x":8036.296,"y":3103.808}
]
```

Units and CRS remain Unknown. The provisional shoelace area of 2,184.83 m² and perimeter calculated from these values are not official measurements until units and drawing scale are confirmed.

### Calibration requirements

1. Obtain the original DWG/DXF or survey export and confirm its source CRS, datum, axis order and drawing units.
2. Obtain at least 4 well-distributed surveyed control points with paired CAD source coordinates and authoritative projected target coordinates. Four or more well-distributed controls are required by the API, including points around the parcel rather than clustered at one corner.
3. The target CRS must be a projected CRS with metre units. Do not use latitude/longitude degrees as the target plane.
4. Run the reviewer-only POST method:
   `egid_core.api.v1.assets.calculate_asset_cad_calibration`
   with the asset name, source CRS, target CRS, source units, control-pair JSON and original vertex JSON.
5. Review the fitted affine coefficients, per-control residuals, RMS residual and maximum residual against the surveyor's stated tolerance. A low RMS alone does not certify the boundary.
6. The endpoint stores transformed projected vertices, area and perimeter with status `Calculated - Pending Review` and `Pending Survey Review`. It never approves or publishes the polygon.
7. Only after an authorized survey reviewer signs off may a separate controlled action mark the boundary Verified and make it eligible for spatial publication.

The calibration engine performs a 2D affine least-squares fit and computes area/perimeter in the target projected plane. It does not infer an EPSG code, perform an unverified datum shift, or convert projected coordinates to WGS84. The geographic pin remains a separate reference point until a trusted CRS transformation is configured.


### Legacy v29 NUCA converter — retained as provenance only

The frozen v29 artifact contains an older approximate converter anchored at drawing coordinates E=379615, N=3342180 and the v30 reference pin 30.2045494, 31.7491197. It applies fixed linear divisors (96,100 and 110,850) to estimate longitude/latitude offsets. This is not a documented projection, datum transformation, or multi-point calibration. It is preserved as historical evidence only and must not be used to georeference the AST-18 boundary or as a substitute for the required four surveyed control points.
