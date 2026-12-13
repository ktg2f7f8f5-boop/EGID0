# EGID0 — Live PostGIS Audit & Map Integration Decision

**Audit date:** 2026-12-13  
**Target branch:** `EGID-UNIFIED-FRAPPE-CORE`  
**Scope:** EGID0 only. EGID1 and the frozen v29 reference are out of scope.  
**Method:** Read-only inspection of the EGID0 Supabase project, repository and Frappe implementation. No database writes or security changes were performed.

## 1. Executive decision

**PostGIS is already installed and operational in EGID0's Supabase PostgreSQL database. It does not need to be installed again.** The current blocker is not PostGIS availability; it is owner-level security remediation, lack of populated spatial records, and the absence of a controlled bridge between the legacy Supabase spatial table and the Frappe system of record.

Recommended architecture:

- Frappe v16 + MariaDB remains the operational system of record for industrial assets, ownership, verification, publication, brokerage and projects.
- Supabase PostGIS is a spatial service only: points, parcel/zone geometries, spatial indexes and spatial queries.
- Every spatial feature is keyed to an immutable Frappe document identifier. Business fields are not independently maintained in the GIS database.
- The browser never receives a Supabase service-role key and never writes directly to PostGIS.
- The map can render its base layers and Frappe-approved point markers without waiting for polygon/GIS integration.

Do not migrate the whole Frappe database to PostgreSQL merely to gain PostGIS. The existing Frappe runtime validation is based on MariaDB 11.8.

## 2. Live database findings

Read-only inspection of the EGID0 project established:

| Item | Observed state |
|---|---|
| Database engine | PostgreSQL 17 |
| PostGIS | Installed, version 3.3.7 |
| PostGIS extension schema | `public` |
| Extension owner | `supabase_admin` |
| Spatial function smoke test | Passed; point WKT and geography distance returned |
| `gis` schema | Not present |
| Spatial columns | `public.industrial_properties.location geography` only |
| Existing spatial indexes | GiST index on `industrial_properties.location` |
| Existing industrial-property rows | 3 |
| Rows with a non-null location | 0 |
| Geometry / polygon records | None found |
| SRID counts for stored locations | None; no non-null locations |

The three existing `industrial_properties` records have status counts of two active and one draft; verification counts are two verified and one pending. These are legacy Supabase records, not proof of live Frappe map data and not approved source records for migration.

The spatial smoke test successfully evaluated a point at SRID 4326 and returned a distance of 963.89 metres to a second point. This confirms that PostGIS functions execute; it does not mean EGID has spatial data populated.

## 3. Security findings — release blocker

The live Supabase Security Advisor still reports:

1. **Critical — RLS disabled on `public.spatial_ref_sys`.** The table is owned by `supabase_admin`; RLS is false. Its ACL currently grants broad privileges, including write privileges, to `anon` and `authenticated`.
2. **Warning — three `public.st_estimatedextent` overloads are SECURITY DEFINER** and have EXECUTE granted to `PUBLIC`, `anon` and `authenticated`.
3. **Warning — PostGIS extension is installed in the exposed `public` schema.**
4. `public.industrial_properties` has RLS enabled and an active+verified public-read policy plus admin-only write policies. However, broad table-level grants to API roles should be reduced to the minimum required by the approved access model.

The affected system-owned objects are owned by `supabase_admin`. The connected application/database role cannot safely change their ownership-controlled settings. Earlier migration attempts did not remediate these findings.

**Do not execute owner-level SQL from the application migration role.** Supabase Support or the extension/table owner must approve and apply the remediation. In particular, enabling RLS on `spatial_ref_sys` without a matching read-only policy can break spatial-reference lookups. The exact policy and grants must be reviewed before the change.

Existing owner-remediation runbook: `POSTGIS_OWNER_REMEDIATION.md`.

### Required security exit criteria

- RLS enabled on `public.spatial_ref_sys`.
- `anon` and `authenticated` have no write privileges on `spatial_ref_sys`; allow only the minimum read access if needed.
- The three `st_estimatedextent` overloads are not executable by `PUBLIC`, `anon` or `authenticated`, unless Supabase documents a platform dependency.
- Supabase confirms the supported location/schema for PostGIS; do not improvise an extension relocation.
- Security Advisor no longer reports the critical RLS finding or the three public SECURITY DEFINER findings.
- PostGIS reference lookup and spatial smoke tests pass after remediation.
- A backup/restore point and support/change record are retained.

## 4. Existing EGID map implementation

The repository already contains a Leaflet-based map presentation:

- Leaflet 1.9.4 is loaded on demand.
- Satellite and street basemaps use Esri tile services.
- Responsive map CSS and map interaction hardening are present.
- The Egypt regional overview uses a neutral country-level view; it is not an industrial asset marker.
- Static/demo asset coordinates are suppressed from the public map.
- The live-map adapter calls the Frappe published-assets API only when `EGID_API_BASE` and `EGIDFrappeClient` are configured.
- The Frappe client deliberately enforces a same-origin base path.

The Frappe API `egid_core.api.v1.assets.list_published` returns only records whose asset verification status is `Verified` and publication status is `Published`. It removes latitude/longitude from the public response unless coordinate status is also `Verified`.

The Frappe `EGID Industrial Asset` DocType already stores latitude, longitude, coordinate source and coordinate review status. It does **not** yet store parcel polygons, plot corners, CAD geometry or official industrial-zone boundaries.

### What can be activated now without PostGIS

Once the application is served from the Frappe origin (or through an approved same-origin reverse proxy), configure the same-origin Frappe API base path and run the existing published-asset marker adapter. The base map can render immediately; verified Frappe points will appear only when real records have approved coordinates.

The GitHub Pages preview is a different origin and is not a live Frappe deployment. Do not bypass the same-origin protection by embedding credentials or exposing a Supabase service key in the browser.

### What requires PostGIS

- Polygon boundaries for plots, blocks, industrial zones and cities.
- CAD/GIS imports with CRS preservation and transformation.
- Point-in-polygon assignment (which industrial zone/block contains a plot).
- Polygon overlap, adjacency and topology checks.
- Spatial filtering by map viewport and nearest-neighbour queries at scale.
- Accurate area/perimeter calculations in an approved projected coordinate system.

## 5. Recommended integration boundary

Use a server-to-server bridge; do not make the browser a second database client.

**Frappe remains authoritative:**
- Asset name / immutable document ID
- Owner and access permissions
- Verification and publication status
- Commercial and legal metadata
- Reviewer and approval audit trail

**PostGIS stores only spatial projections:**
- `frappe_asset_id` (unique external key)
- geometry type and geometry
- source file / source reference
- declared source CRS / SRID
- normalized display geometry (only after reviewed transformation)
- import batch, geometry validation result, reviewer and approval timestamp
- revision / sync timestamp

**Recommended request flow:**

1. Staff member uploads a reviewed GIS/CAD source through the controlled Frappe workflow.
2. Frappe records the source file and import batch, with private-file access and audit metadata.
3. A server-side integration sends the spatial payload to a restricted GIS endpoint.
4. GIS staging validates declared CRS, geometry type, SRID, coordinate ranges and topology; invalid or ambiguous files are rejected.
5. EGID reviewer previews and approves the geometry.
6. Only approved geometries become available to the map read endpoint.
7. The map receives a minimal GeoJSON/feature projection; customer and commercial fields continue to come from Frappe.

A Supabase Edge Function or a restricted server-side PostgreSQL connection can implement the bridge. Select one only after the security remediation and secret-management review. Never place a service-role key, database password or private API credential in `index.html`, frontend JavaScript, or a public environment variable.

## 6. Spatial data and CRS rules

- Do not infer CRS from coordinate magnitudes or from a CAD file's appearance.
- Require a declared source CRS/SRID and retain the original source geometry.
- Use EPSG:4326 for web-map display output where appropriate; do not treat it as the correct measurement CRS for every engineering calculation.
- For metric area/distance calculations, use a verified, approved projected CRS for the specific source region. Validate it against control points and authoritative source metadata before transforming.
- Reject invalid polygons and self-intersections; do not silently auto-correct and publish.
- A plot's map outline is an informational spatial representation, not legal title or a cadastral survey unless the source is officially verified as such.
- Never populate industrial-zone or plot boundaries from guessed coordinates or generic map imagery.

## 7. Map release phases

### Phase A — restore live point maps (no PostGIS dependency)
- Deploy the map page within the Frappe origin or approved same-origin proxy.
- Configure the Frappe API base path.
- Confirm Leaflet library and both tile layers load in a real browser session.
- Add test records only in a non-production test site; verify that unpublished/unverified assets never appear.
- Review and approve actual asset coordinates through the Frappe coordinate workflow.
- Confirm the published-asset endpoint returns only verified, published locations.

### Phase B — close PostGIS owner security
- Open/complete the Supabase owner-level support remediation.
- Re-run Security Advisor and the PostGIS smoke tests.
- Reduce broad table grants on legacy spatial tables after checking their intended policies.
- Decide, with Supabase support, whether the extension can remain in `public` or must be relocated through the supported process.

### Phase C — introduce spatial projection tables
- Create a non-exposed GIS schema and restricted roles only after Phase B.
- Add GiST indexes and a unique Frappe asset key.
- Add approved point and polygon storage, CRS metadata, import batches and geometry QA.
- Add read endpoints with bounded viewport queries and minimal output.
- Add server-side sync and reconciliation tests.

### Phase D — controlled data import
- Start with 10th of Ramadan, then Badr, New Cairo, Obour, Sadat and Borg El Arab.
- Import only approved official or user-supplied source plans with declared CRS.
- Compare CAD control points, plot corners and official references.
- Keep each import in staging until reviewed; no bulk publication.
- Test three-property comparisons and point-in-polygon assignment.

## 8. Changes made during this audit

- Read-only inspection only; no live Supabase database objects, grants, RLS policies, extensions, rows or migrations were modified.
- No production deployment or EGID1 change.
- No PostGIS service key or database secret was added to the repository.
- The audit confirms that PostGIS is technically connectable, but direct activation is blocked until owner-level security findings are closed and the Frappe-to-GIS data boundary is implemented.
