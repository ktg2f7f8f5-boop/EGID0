import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const install = await readFile(new URL("../frappe_app/egid_core/install.py", import.meta.url), "utf8");
const bootstrap = await readFile(new URL("../frappe_app/egid_core/api/v1/bootstrap.py", import.meta.url), "utf8");
const assets = await readFile(new URL("../frappe_app/egid_core/api/v1/assets.py", import.meta.url), "utf8");

test("EGID roles separate customer portal access from internal Desk access", () => {
  assert.match(install, /"EGID Client": False/);
  assert.match(install, /"EGID Verification Officer": True/);
  assert.match(install, /"EGID Brokerage Officer": True/);
  assert.match(install, /def before_install\(\)/);
  assert.match(install, /def after_install\(\)/);
});

test("bootstrap returns role-derived workflow capabilities and public catalogue access", () => {
  assert.match(bootstrap, /"read_published_assets": True/);
  assert.match(bootstrap, /"submit_asset": authenticated/);
  assert.match(bootstrap, /"create_inquiry": authenticated/);
  assert.match(bootstrap, /"review_assets": bool\(role_set\.intersection/);
  assert.match(bootstrap, /"manage_inquiries": bool\(role_set\.intersection/);
});

test("authenticated customer inquiry endpoint does not require Desk access", () => {
  const inquiry = assets.slice(assets.indexOf("def submit_inquiry"), assets.indexOf("def review_asset"));
  assert.match(inquiry, /frappe\.session\.user == "Guest"/);
  assert.match(inquiry, /asset_doc\.verification_status != "Verified"/);
  assert.match(inquiry, /asset_doc\.publication_status != "Published"/);
  assert.match(inquiry, /doc\.insert\(ignore_permissions=True\)/);
});
