import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const schema = JSON.parse(await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_industrial_asset/egid_industrial_asset.json", import.meta.url), "utf8"));
const api = await readFile(new URL("../frappe_app/egid_core/api/v1/assets.py", import.meta.url), "utf8");
const clientSource = await readFile(new URL("../frontend/egid-frappe-client.js", import.meta.url), "utf8");
const workflowSource = await readFile(new URL("../frontend/egid-frappe-workflows.js", import.meta.url), "utf8");
const html = await readFile(new URL("../index.html", import.meta.url), "utf8");
const document = await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_industrial_asset/egid_industrial_asset.py", import.meta.url), "utf8");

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
  assert.match(api, /"EGID Verification Officer" in frappe\.get_roles\(\)/);
  assert.match(api, /"System Manager" in frappe\.get_roles\(\)/);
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


test("V4-derived service catalogue is seeded as drafts and shown only from the live published API", async () => {
  const catalog = JSON.parse(await readFile(new URL("../frappe_app/egid_core/egid_services/service_catalog_seed_ar.json", import.meta.url), "utf8"));
  const canonicalCatalog = JSON.parse(await readFile(new URL("../content/egid-service-catalog.ar.json", import.meta.url), "utf8"));
  const install = await readFile(new URL("../frappe_app/egid_core/install.py", import.meta.url), "utf8");
  const contentApi = await readFile(new URL("../frappe_app/egid_core/api/v1/content.py", import.meta.url), "utf8");
  const client = await readFile(new URL("../frontend/egid-frappe-client.js", import.meta.url), "utf8");
  const workflows = await readFile(new URL("../frontend/egid-frappe-workflows.js", import.meta.url), "utf8");
  const serviceSchema = JSON.parse(await readFile(new URL("../frappe_app/egid_core/egid_services/doctype/egid_service_catalog_item/egid_service_catalog_item.json", import.meta.url), "utf8"));
  assert.equal(catalog.services.length, 15);
  assert.deepEqual(catalog.services, canonicalCatalog.services);
  assert.ok(catalog.services.every(item => item.publication_status === "مسودة" && item.indexing_status === "noindex" && item.availability_status === "قيد الإعداد"));
  assert.ok(catalog.services.every(item => ["title_en","category_en","description_en","deliverables_en","limitations_en"].every(field => Boolean(item[field]))));
  assert.match(install, /def seed_service_catalog_drafts/);
  assert.match(install, /if frappe\.db\.exists\(doctype, code\):\s+continue/);
  assert.match(install, /"publication_status": "Draft"/);
  assert.match(install, /"indexing_status": "Noindex"/);
  assert.match(contentApi, /def list_published_service_catalog/);
  assert.match(contentApi, /allow_guest=True, methods=\["GET"\]/);
  assert.match(contentApi, /PUBLIC_SERVICE_FIELDS/);
  const serviceFields = new Set(serviceSchema.fields.map(field => field.fieldname));
  for (const field of ["title_en","category_en","description_en","deliverables_en","limitations_en"]) assert.ok(serviceFields.has(field));
  assert.match(client, /listPublishedServiceCatalog/);
  assert.match(workflows, /mountServiceCatalog/);
  assert.match(workflows, /mountServiceDetail/);
  assert.match(workflows, /staticList\.hidden = true/);
  assert.match(workflows, /staticModeChips\.hidden = true/);
});
