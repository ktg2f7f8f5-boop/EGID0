import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const bridge = await readFile(new URL("../frontend/egid-frappe-workflows.js", import.meta.url), "utf8");
const html = await readFile(new URL("../index.html", import.meta.url), "utf8");
const api = await readFile(new URL("../frappe_app/egid_core/api/v1/assets.py", import.meta.url), "utf8");

test("live workflow bridge is loaded after the Frappe client and is inert without explicit backend configuration", () => {
  assert.match(html, /frontend\/egid-frappe-client\.js/);
  assert.match(html, /frontend\/egid-frappe-workflows\.js/);
  assert.ok(html.indexOf("frontend/egid-frappe-client.js") < html.indexOf("frontend/egid-frappe-workflows.js"));
  assert.match(bridge, /const configured = \(\) => Boolean\(String\(window\.EGID_API_BASE \|\| ""\)\.trim\(\)\)/);
  assert.match(bridge, /if \(!configured\(\)\) return \[\]/);
  assert.match(bridge, /Official inquiries will be enabled when the EGID server is connected/);
});

test("public opportunity cards use the live verified catalogue when a backend is configured", () => {
  assert.match(html, /const allAssets = \(\) => window\.EGID_API_BASE \? \[\.\.\.\(window\.EGID_REMOTE_ASSETS \|\| \[\]\)\]/);
  assert.match(bridge, /listPublishedAssets\(\{ start: 0, page_length: 50 \}\)/);
  assert.match(bridge, /window\.EGID_REMOTE_ASSETS = rows\.map\(mapAsset\)/);
  assert.match(api, /"verification_status": "Verified"/);
  assert.match(api, /"publication_status": "Published"/);
});

test("live asset submission requires an authenticated Frappe session and server capability", () => {
  assert.match(bridge, /ctx\.authenticated/);
  assert.match(bridge, /ctx\.capabilities\.submit_asset/);
  assert.match(bridge, /submitIndustrialAsset\(form\)/);
  assert.match(bridge, /window\.requireAuth = function/);
  assert.match(bridge, /window\.location\.assign\(base \+ "\/login\?redirect-to="/);
  assert.match(bridge, /if \(!configured\(\)\) return previewRequireAuth\(label, callback\)/);
});

test("live inquiry creation is linked to the selected asset and requires authenticated capability", () => {
  assert.match(html, /data-egid-inquiry=/);
  assert.match(bridge, /submitAssetInquiry\(form\)/);
  assert.match(bridge, /asset: id/);
  assert.match(bridge, /ctx\.capabilities\.create_inquiry/);
  assert.match(bridge, /contact_phone/);
});

test("backend operations panel derives reviewer and brokerage access from Frappe capabilities", () => {
  assert.match(bridge, /ctx\.capabilities\.review_assets/);
  assert.match(bridge, /ctx\.capabilities\.manage_inquiries/);
  assert.match(bridge, /listReviewQueue\(\{ verification_status: "Pending Review"/);
  assert.match(bridge, /listReviewQueue\(\{ verification_status: "Verified"/);
  assert.match(bridge, /reviewAsset\(\{ asset: id, decision:/);
  assert.match(bridge, /publishAsset\(\{ asset: publish\.dataset\.id \}\)/);
  assert.match(bridge, /listInquiries\(\{ page_length: 50 \}\)/);
  assert.match(bridge, /updateInquiry\(\{ inquiry: id, status, assigned_to \}\)/);
});

test("live asset listing does not silently fall back to demo assets when backend is configured", () => {
  assert.match(html, /window\.EGID_API_BASE \? \[\.\.\.\(window\.EGID_REMOTE_ASSETS \|\| \[\]\)\] : \[\.\.\.DATA\.assets/);
  assert.match(bridge, /window\.EGID_REMOTE_ASSETS = \[\]/);
});
