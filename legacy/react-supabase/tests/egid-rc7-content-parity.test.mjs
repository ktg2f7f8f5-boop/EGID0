import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";

const root = process.cwd();
const read = (p) => fs.readFileSync(path.join(root, p), "utf8");
const content = read("frappe_app/egid_core/api/v1/rc7_content.py");
const api = read("frappe_app/egid_core/api/v1/rc7_catalog.py");
const assetApi = read("frappe_app/egid_core/api/v1/assets.py");
const hooks = read("frappe_app/egid_core/hooks.py");
const portal = read("frappe_app/egid_core/public/js/egid-portal-rc7-catalog.js");
const portalHtml = read("frappe_app/egid_core/www/egid-portal.html");
const assetReviewPage = read("frappe_app/egid_core/egid_core/page/egid_asset_review/egid_asset_review.js");
const assetReviewPageJson = JSON.parse(read("frappe_app/egid_core/egid_core/page/egid_asset_review/egid_asset_review.json"));
const projectWorkspace = read("frappe_app/egid_core/config/egid_projects.py");
const workflowSource = read(".github/workflows/egid-unified-core-checks.yml");
const runtimeSmoke = read("frappe_app/egid_core/tests/smoke.py");
const styles = read("frappe_app/egid_core/public/css/egid-portal-rc7-catalog.css");
const register = read("docs/EGID_RC7_TO_V16_CONTENT_PARITY_REGISTER_2026-12-13.md");
const stageDoctype = read("frappe_app/egid_core/egid_projects/doctype/egid_project_stage_template/egid_project_stage_template.json");
const workflowDoctype = read("frappe_app/egid_core/egid_projects/doctype/egid_operating_workflow_template/egid_operating_workflow_template.json");

test("RC7 content reference preserves the complete top-level template counts", () => {
  assert.match(content, /PROJECT_STAGES\s*=\s*\[/);
  assert.match(content, /OPTIONAL_STAGES\s*=\s*\[/);
  assert.match(content, /SERVICE_CATEGORIES\s*=\s*\[/);
  assert.match(content, /OPERATING_WORKFLOWS\s*=\s*\[/);
  assert.match(content, /GUIDE_SECTIONS\s*=\s*\[/);
  assert.match(content, /CONTENT_STATUS\s*=\s*"Draft - EGID Review Required"/);
  assert.match(register, /\| Main project stages \| 13 \|/);
  assert.match(register, /\| Optional project extensions \| 5 \|/);
  assert.match(register, /\| Service categories \| 13 \|/);
  assert.match(register, /\| Operating workflows \| 7 \|/);
});

test("service import is draft-only, idempotent and privileged", () => {
  assert.match(api, /def seed_rc7_service_catalog_drafts\(\)/);
  assert.match(api, /_require_system_manager\("rc7_service_catalog_seed"\)/);
  assert.match(api, /frappe\.db\.get_value\("EGID Service Catalog Item", \{"service_code": code\}, "name"\)/);
  assert.match(api, /"publication_status": "Draft"/);
  assert.match(api, /"indexing_status": "Noindex"/);
  assert.match(api, /"availability_status": "قيد الإعداد"/);
  const seedFunction = api.slice(api.indexOf("def seed_rc7_service_catalog_drafts"));
  assert.doesNotMatch(seedFunction, /"publication_status":\s*"Published"/);
});

test("public services and opportunities are sourced only from published Frappe records", () => {
  assert.match(api, /"guide_sections": GUIDE_SECTIONS/);
  assert.match(api, /"publication_status": "Published"/);
  assert.match(api, /"availability_status": \["in", \["متاحة"/);
  assert.match(portal, /egid_core\.api\.v1\.assets\.list_published/);
  assert.match(portal, /egid_core\.api\.v1\.rc7_catalog\.get_published_service_catalog/);
  assert.match(portal, /Only assets reviewed and published by EGID appear here/);
  assert.doesNotMatch(portal, /localStorage|sessionStorage|service_role/);
});

test("RC7 reference stages remain visibly pending review, not live workflow state", () => {
  assert.match(api, /Pending EGID operational\/legal review/);
  assert.match(portal, /pending EGID review/);
  assert.match(portal, /لا تمثل حالة مشروعك الفعلية/);
  assert.match(portal, /Seven reference operating workflows/);
});

test("portal enhancements load additively through native Frappe hooks", () => {
  assert.match(hooks, /web_include_js = \["\/assets\/egid_core\/js\/egid-portal-rc7-catalog\.js"\]/);
  assert.match(hooks, /web_include_css = \["\/assets\/egid_core\/css\/egid-portal-rc7-catalog\.css"\]/);
  assert.match(portal, /document\.getElementById\("egid-portal"\)/);
  assert.match(styles, /@media\(max-width:640px\)/);
});

test("approved CAD evidence and external map references remain gated", () => {
  assert.match(portal, /a\.cad_calibration_status === "Approved"/);
  assert.match(portal, /a\.cad_boundary_review_status === "Verified"/);
  assert.match(portal, /a\.cad_map_vertices_json/);
  assert.match(portal, /a\.coordinate_status === "Verified"/);
  assert.match(portal, /a\.apple_maps_url/);
  assert.match(portal, /openstreetmap\.org/);
});


test("customer personal guide searches published records and complete RC7 reference content", () => {
  assert.match(portal, /id="egid-customer-guide"/);
  assert.match(portal, /id="egid-guide-query"/);
  assert.match(portal, /function searchGuide\(query\)/);
  assert.match(portal, /guideCatalog\.categories = data\.service_categories/);
  assert.match(portal, /guideCatalog\.stages =/);
  assert.match(portal, /guideCatalog\.workflows =/);
  assert.match(portal, /guideCatalog\.map =/);
  assert.match(portal, /مرجع قيد المراجعة/);
  assert.match(portal, /Published and available/);
  assert.match(portal, /data-guide-target/);
  assert.match(portal, /scrollIntoView/);
  assert.match(portal, /No published result matched your search/);
});

test("V29-inspired quick navigation only links to real customer portal sections", () => {
  assert.match(portal, /className = "egid-portal__quick-nav"/);
  assert.match(portal, /egid-portal-projects/);
  assert.match(portal, /egid-portal-requests/);
  assert.match(portal, /egid-portal-map/);
  assert.match(styles, /safe-area-inset-bottom/);
  assert.match(styles, /position:fixed/);
  assert.match(styles, /scroll-margin-top/);
});


test("all nine RC7 sections are searchable and only real V16 customer anchors are actionable", () => {
  assert.match(content, /"code":"home"/);
  assert.match(content, /"code":"projects"/);
  assert.match(content, /"code":"market"/);
  assert.match(content, /"code":"deal"/);
  assert.match(content, /"code":"services"/);
  assert.match(content, /"code":"licenses"/);
  assert.match(content, /"code":"account"/);
  assert.match(content, /"code":"request"/);
  assert.match(content, /"code":"detail"/);
  assert.match(portal, /guideCatalog\.pages = data\.guide_sections/);
  assert.match(portal, /type === "page" \? \(item\.target_id \|\| ""\)/);
  assert.match(portal, /No standalone customer page is enabled/);
  assert.match(portal, /egid-portal-projects/);
  assert.match(portal, /egid-portal-requests/);
});


test("customer guide expands common Arabic and English industrial intents", () => {
  assert.match(portal, /synonymGroups/);
  assert.match(portal, /start a factory/);
  assert.match(portal, /تراخيص/);
  assert.match(portal, /production line/);
  assert.match(portal, /workforce/);
  assert.match(portal, /calibration/);
});

test("native customer portal draws CAD parcel geometry and side dimensions only after both review gates", () => {
  assert.match(portal, /a\.cad_calibration_status === "Approved"/);
  assert.match(portal, /a\.cad_boundary_review_status === "Verified"/);
  assert.match(portal, /a\.cad_transformed_vertices_json/);
  assert.match(portal, /egid-portal__parcel-svg/);
  assert.match(portal, /sideLabels/);
  assert.match(portal, /toFixed\(2\)\} m/);
  assert.match(portal, /cad_map_vertices_json/);
  assert.match(styles, /\.egid-portal__parcel-svg/);
});

test("customer portal map links are restricted to approved HTTPS map hosts", () => {
  assert.match(portal, /const safeMapUrl =/);
  assert.match(portal, /url\.protocol === "https:"/);
  assert.match(portal, /allowed\.includes\(url\.hostname\)/);
  assert.match(portal, /safeMapUrl\(a\.google_maps_url\)/);
  assert.match(portal, /safeMapUrl\(a\.apple_maps_url\)/);
});

test("native portal re-renders bilingual opportunity, service and journey content after language changes", () => {
  assert.match(portal, /let lastAssets = \[\]/);
  assert.match(portal, /let lastServices = \[\]/);
  assert.match(portal, /let lastReference = null/);
  assert.match(portal, /if \(lastAssets\.length\) renderAssets\(lastAssets\)/);
  assert.match(portal, /if \(lastServices\.length\) renderServices\(lastServices\)/);
  assert.match(portal, /if \(lastReference\) renderReference\(lastReference\)/);
});

test("native Frappe map draws cadastral polygons only after calibration and boundary approval", () => {
  assert.match(portalHtml, /asset\.cad_calibration_status === "Approved"/);
  assert.match(portalHtml, /asset\.cad_boundary_review_status === "Verified"/);
  assert.match(portalHtml, /asset\.cad_map_vertices_json/);
  assert.match(portalHtml, /window\.L\.polygon\(coordinates/);
  assert.match(portalHtml, /mapState\.polygons\.clearLayers\(\)/);
  assert.match(portalHtml, /Parcel polygons appear only after CAD calibration and boundary review are approved/);
});

test("native Frappe portal inline map and account scripts parse without syntax errors", () => {
  const scripts = [...portalHtml.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/gi)];
  assert.ok(scripts.length >= 1, "expected native portal inline script");
  for (const match of scripts) assert.doesNotThrow(() => new vm.Script(match[1]));
});

test("native Desk page provides restricted human CAD calibration and boundary review", () => {
  assert.equal(assetReviewPageJson.page_name, "egid-asset-review");
  assert.deepEqual(assetReviewPageJson.roles.map(row => row.role).sort(), ["EGID Verification Officer","System Manager"].sort());
  assert.match(assetReviewPage, /list_review_queue/);
  assert.match(assetReviewPage, /calculate_asset_cad_calibration/);
  assert.match(assetReviewPage, /review_asset_cad_boundary/);
  assert.match(assetReviewPage, /At least four well-distributed/);
  assert.match(assetReviewPage, /Google\/Apple pin as a control point/);
  assert.match(assetReviewPage, /Calculated - Pending Review/);
  assert.match(assetReviewPage, /Publishing remains a separate gate/i);
  assert.match(projectWorkspace, /egid-asset-review/);
  assert.match(workflowSource, /egid_asset_review\/egid_asset_review\.js/);
});

test("reviewer queue exposes restricted calibration residuals and transformed geometry evidence", () => {
  const queue = assetApi.slice(assetApi.indexOf("def list_review_queue"), assetApi.indexOf("def list_inquiries"));
  for (const field of ["cad_control_points_json","cad_control_residuals_json","cad_transformed_vertices_json","cad_map_vertices_json"]) {
    assert.match(queue, new RegExp('"' + field + '"'));
  }
  assert.match(assetReviewPage, /calibrationEvidence\(asset\)/);
  assert.match(assetReviewPage, /Transformed parcel geometry preview/);
  assert.match(assetReviewPage, /Control-point residual evidence/);
  assert.match(assetReviewPage, /Calculation is not approval/);
});

test("Frappe v16 runtime smoke gate protects AST-18 and reviewer desk", () => {
  assert.match(runtimeSmoke, /Missing restricted EGID Asset & CAD Review Desk page/);
  assert.match(runtimeSmoke, /EGID Verification Officer/);
  assert.match(runtimeSmoke, /AST-18 must remain pending review and unpublished/);
  assert.match(runtimeSmoke, /AST-18 must not be calibrated or approved without survey evidence/);
  assert.match(runtimeSmoke, /Missing CAD evidence fields/);
});

test("CAD boundary decision requires documented human review and complete survey evidence", () => {
  const review = assetApi.slice(assetApi.indexOf("def review_asset_cad_boundary"), assetApi.indexOf("def calculate_asset_cad_calibration"));
  assert.match(review, /required=True/);
  assert.match(review, /At least four survey control points/);
  assert.match(review, /Explicit CAD units and source\/target CRS definitions/);
  assert.match(review, /Complete finite calibration, residual and transformed-boundary evidence/);
  assert.match(review, /doc\.add_comment\("Edit"/);
});
