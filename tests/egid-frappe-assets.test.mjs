import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const schema = JSON.parse(await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_industrial_asset/egid_industrial_asset.json", import.meta.url), "utf8"));
const api = await readFile(new URL("../frappe_app/egid_core/api/v1/assets.py", import.meta.url), "utf8");
const clientSource = await readFile(new URL("../frontend/egid-frappe-client.js", import.meta.url), "utf8");
const workflowSource = await readFile(new URL("../frontend/egid-frappe-workflows.js", import.meta.url), "utf8");
const html = await readFile(new URL("../index.html", import.meta.url), "utf8");
const document = await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_industrial_asset/egid_industrial_asset.py", import.meta.url), "utf8");
const security = await readFile(new URL("../frappe_app/egid_core/security.py", import.meta.url), "utf8");

test("industrial asset Frappe schema preserves bilingual and separate commercial property fields", () => {
  const fields = new Map(schema.fields.map(field => [field.fieldname, field]));
  for (const field of [
    "title_ar", "title_en", "description_ar", "description_en",
    "land_area_sqm", "built_area_sqm", "asking_price", "currency",
    "license_status", "license_expiry_date",
  ]) assert.ok(fields.has(field), "missing DocType field: " + field);
  assert.notEqual("land_area_sqm", "built_area_sqm");
  assert.equal(fields.get("currency").options, "EGP\nUSD\nEUR");
  assert.match(fields.get("license_status").description, /not a legal certification/i);
});

test("asset submission validates commercial values and controlled licence state", () => {
  assert.match(api, /land_area_value = optional_non_negative_number/);
  assert.match(api, /built_area_value = optional_non_negative_number/);
  assert.match(api, /price_value = optional_non_negative_number/);
  assert.match(api, /currency not in \("EGP", "USD", "EUR"\)/);
  assert.match(api, /"license_status": "under_review"/);
  assert.doesNotMatch(api.slice(api.indexOf("def submit_asset"), api.indexOf("def submit_inquiry")), /license_status=None|license_status=/);
  assert.match(api, /"land_area_sqm": land_area_value/);
  assert.match(api, /"built_area_sqm": built_area_value/);
  assert.match(api, /"asking_price": price_value/);
  assert.match(document, /for fieldname in \("land_area_sqm", "built_area_sqm", "asking_price"\)/);
  assert.match(document, /self\.currency not in \("EGP", "USD", "EUR"\)/);
  assert.match(document, /self\.license_status and self\.license_status not in/);
  assert.match(document, /"license_status", "license_expiry_date"/);
});

test("public industrial asset projection exposes approved bilingual fields but not private review evidence", () => {
  const projection = api.slice(api.indexOf("def list_published"), api.indexOf("def submit_asset"));
  assert.match(projection, /"title_ar", "title_en", "description_ar", "description_en"/);
  assert.match(projection, /"license_status", "license_expiry_date"/);
  assert.doesNotMatch(projection, /internal_notes|ownership_reference|building_permit_reference/);
  assert.match(projection, /row\.get\("license_status"\) not in \("valid", "renewed"\)/);
  assert.match(projection, /row\["license_expiry_date"\] = None/);
});


test("licence evidence status can only be changed through an authorized human review action", () => {
  assert.match(api, /def review_asset_license\(asset, decision, expiry_date=None, notes=None\)/);
  assert.match(api, /"license_status", "license_expiry_date",/);
  assert.match(clientSource, /reviewAssetLicense: \(input\) => request\("egid_core\.api\.v1\.assets\.review_asset_license", input, "POST"\)/);
  assert.match(workflowSource, /data-egid-license-review/);
  assert.match(api, /from egid_core\.security import require_verification_officer/);
  assert.match(api, /require_verification_officer\("industrial_asset_license_review"\)/);
  const verifier = security.slice(security.indexOf("def require_verification_officer"), security.indexOf("def require_compliance_operator"));
  assert.ok(verifier.length > 0, "verification officer guard must exist");
  assert.match(verifier, /_roles_for\(user\)/);
  assert.match(verifier, /"EGID Verification Officer" not in roles/);
  assert.match(verifier, /"System Manager", "EGID Owner", "EGID Finance Officer"/);
  assert.match(verifier, /"EGID Project Manager", "EGID Brokerage Officer", "EGID Read Only Auditor"/);
  assert.match(verifier, /user in \{"Guest", "Administrator"\}/);
  assert.match(verifier, /_deny\(action, user, roles, "verification_role_missing_or_conflicted"\)/);
  assert.match(api, /allowed = \("valid", "renewed", "renewal_required", "expired", "unavailable"\)/);
  assert.match(api, /_save_asset_workflow\(doc\)/);
  assert.match(document, /"license_status", "license_expiry_date"/);
});


test("live property submission form collects bilingual and separate commercial data without client licence approval", () => {
  for (const id of ["na-title-ar", "na-title-en", "na-land-area", "na-built-area", "na-asking-price", "na-currency", "na-description-ar", "na-description-en", "na-license-expiry"]) {
    assert.ok(html.includes('id="' + id + '"'), "missing live form field: " + id);
  }
  for (const field of ["title_ar", "title_en", "land_area_sqm", "built_area_sqm", "asking_price", "currency", "description_ar", "description_en", "license_expiry_date"]) {
    assert.ok(workflowSource.includes(field + ":"), "missing live adapter mapping: " + field);
  }
  assert.match(api, /"license_status": "under_review"/);
});


test("industrial asset coordinates are submitted as unverified evidence and only exposed publicly after human review", () => {
  const fields = new Map(schema.fields.map(field => [field.fieldname, field]));
  for (const field of ["latitude", "longitude", "coordinate_source", "coordinate_status", "coordinate_reviewed_by", "coordinate_reviewed_on"]) {
    assert.ok(fields.has(field), "missing coordinate field: " + field);
  }
  assert.match(api, /latitude_value = optional_coordinate/);
  assert.match(api, /longitude_value = optional_coordinate/);
  assert.match(api, /coordinate_status.*Submitted/);
  assert.match(api, /def review_asset_coordinates/);
  assert.match(api, /EGID Verification Officer/);
  assert.match(api, /coordinate_status.*Verified/);
  assert.match(api, /row\["latitude"\] = None/);
  assert.match(api, /row\["longitude"\] = None/);
  assert.match(document, /coordinate_statuses/);
  assert.match(document, /New assets cannot contain pre-verified coordinates/);
});


test("coordinate submission UI and reviewer action are wired to authenticated Frappe endpoints", async () => {
  const workflows = await readFile(new URL("../frontend/egid-frappe-workflows.js", import.meta.url), "utf8");
  const client = await readFile(new URL("../frontend/egid-frappe-client.js", import.meta.url), "utf8");
  assert.match(workflows, /na-latitude/);
  assert.match(workflows, /na-longitude/);
  assert.match(workflows, /data-egid-coordinate-review/);
  assert.match(workflows, /reviewAssetCoordinates/);
  assert.match(client, /egid_core\.api\.v1\.assets\.review_asset_coordinates/);
});


test("published opportunity projection carries CAD measurements and withholds unapproved parcel vertices", () => {
  const projection = api.slice(api.indexOf("def list_published"), api.indexOf("def submit_asset"));
  for (const field of ["cad_source_crs", "cad_target_crs", "cad_source_units", "cad_calibration_status", "cad_measured_area_sqm", "cad_perimeter_m", "cad_transformed_vertices_json"]) {
    assert.ok(projection.includes('"'+field+'"'), "published projection missing "+field);
  }
  assert.match(projection, /cad_calibration_status.*Approved/);
  assert.match(projection, /cad_boundary_review_status.*Verified/);
  assert.match(projection, /cad_transformed_vertices_json.*None/);
});

test("review queue and authenticated UI expose CAD calibration and boundary review actions", async () => {
  const workflows = await readFile(new URL("../frontend/egid-frappe-workflows.js", import.meta.url), "utf8");
  const client = await readFile(new URL("../frontend/egid-frappe-client.js", import.meta.url), "utf8");
  const queue = api.slice(api.indexOf("def list_review_queue"), api.indexOf("def list_inquiries"));
  for (const field of ["cad_source_vertices_json", "cad_source_crs", "cad_target_crs", "cad_source_units", "cad_calibration_status"]) {
    assert.ok(queue.includes('"'+field+'"'), "review queue missing "+field);
  }
  assert.match(api, /def calculate_asset_cad_calibration/);
  assert.match(api, /def review_asset_cad_boundary/);
  assert.match(workflows, /data-egid-cad-calibrate/);
  assert.match(workflows, /data-egid-cad-review/);
  assert.match(client, /calculate_asset_cad_calibration/);
  assert.match(client, /review_asset_cad_boundary/);
});

test("opportunity detail renders reviewed parcel outline, side lengths, CRS and map links", async () => {
  const html = await readFile(new URL("../index.html", import.meta.url), "utf8");
  const workflows = await readFile(new URL("../frontend/egid-frappe-workflows.js", import.meta.url), "utf8");
  assert.match(html, /cadOpportunityDetails/);
  assert.match(html, /cadTransformedVertices/);
  assert.match(html, /Target projected CRS/);
  assert.match(html, /maps\.apple\.com/);
  assert.match(workflows, /cadTargetCrs/);
  assert.match(workflows, /cadMeasuredAreaSqm/);
  assert.match(workflows, /cadBoundaryReviewStatus/);
});


test("approved CAD boundary is transformed to WGS84 for the map and remains hidden before review", () => {
  assert.match(api, /from pyproj import CRS, Transformer/);
  assert.match(api, /Transformer\.from_crs\(target_definition, CRS\.from_epsg\(4326\), always_xy=True\)/);
  assert.match(api, /cad_map_vertices_json/);
  assert.match(api, /cad_calibration_status.*Approved/);
  assert.match(api, /cad_boundary_review_status.*Verified/);
});

test("live map draws parcel polygons only from the approved WGS84 API projection", async () => {
  const map = await readFile(new URL("../frontend/egid-map-polish.js", import.meta.url), "utf8");
  assert.match(map, /asset\.cad_map_vertices_json/);
  assert.match(map, /window\.L\.polygon/);
  assert.match(map, /WGS84 vertices after both CAD calibration and boundary approval/);
});


test("submitted reference pins retain both Google and Apple navigation links without implying verified geometry", () => {
  const fields = new Map(schema.fields.map(field => [field.fieldname, field]));
  assert.ok(fields.has("apple_maps_url"));
  assert.equal(fields.get("apple_maps_url").read_only, 1);
  assert.equal(fields.get("apple_maps_url").permlevel, 1);
  const publicProjection = api.slice(api.indexOf("def list_published"), api.indexOf("def submit_asset"));
  const reviewQueue = api.slice(api.indexOf("def list_review_queue"), api.indexOf("def list_inquiries"));
  assert.match(publicProjection, /"apple_maps_url"/);
  assert.match(reviewQueue, /"apple_maps_url"/);
  assert.match(api, /"apple_maps_url": "https:\/\/maps\.apple\.com\/\?ll=30\.2045514,31\.7491324/);
  const seed = api.slice(api.indexOf("def ensure_plot18_reference_draft"), api.indexOf("def create_plot18_reference_draft"));
  assert.match(seed, /if existing:/);
  assert.match(seed, /reference_defaults =/);
  assert.match(seed, /if not doc\.get\(fieldname\):/);
  assert.match(seed, /"latitude": 30\.2045514/);
  assert.match(seed, /"longitude": 31\.7491324/);
  assert.match(seed, /backfilled_fields/);
  assert.match(seed, /_save_asset_workflow\(doc\)/);
  assert.match(seed, /dtAsXnwoXrsTe8m46/);
  assert.match(workflowSource, /appleMapsUrl: row\.apple_maps_url/);
  assert.match(workflowSource, /item\.google_maps_url/);
  assert.match(workflowSource, /item\.apple_maps_url/);
  assert.match(workflowSource, /function renderCadSourceSketch/);
  assert.match(workflowSource, /stroke-dasharray="6 4"/);
  assert.match(workflowSource, /Drawing units only — unconfirmed/);
  assert.match(workflowSource, /maps\.google\.com\/maps\?q=/);
  assert.match(workflowSource, /item\.latitude != null && item\.longitude != null/);
  assert.match(html, /a\.appleMapsUrl/);
  assert.match(html, /reference pin/);
  assert.match(html, /موقع مرجعي/);
});

test("PWA release refresh invalidates stale EGID caches without deleting other app caches", async () => {
  const serviceWorker = await readFile(new URL("../sw.js", import.meta.url), "utf8");
  assert.match(serviceWorker, /egid-v29-customer-guide-navigation-20261213/);
  assert.match(serviceWorker, /new Request\(path, \{ cache: 'reload' \}\)/);
  assert.match(serviceWorker, /key\.startsWith\(CACHE_PREFIX\) && key !== CACHE_VERSION/);
  assert.match(serviceWorker, /fetch\(new Request\(request, \{ cache: 'no-store' \}\)\)/);
  assert.match(serviceWorker, /self\.skipWaiting\(\)/);
  assert.match(serviceWorker, /self\.clients\.claim\(\)/);
  assert.doesNotMatch(serviceWorker, /keys\.filter\(\(key\) => key !== CACHE_VERSION\)/);
});
