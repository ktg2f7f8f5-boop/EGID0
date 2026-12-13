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
