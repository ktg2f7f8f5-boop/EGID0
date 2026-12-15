import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const install = await readFile(new URL("../frappe_app/egid_core/install.py", import.meta.url), "utf8");
const bootstrap = await readFile(new URL("../frappe_app/egid_core/api/v1/bootstrap.py", import.meta.url), "utf8");
const assets = await readFile(new URL("../frappe_app/egid_core/api/v1/assets.py", import.meta.url), "utf8");

const hooks = await readFile(new URL("../frappe_app/egid_core/hooks.py", import.meta.url), "utf8");

test("EGID roles separate customer portal access from internal Desk access", () => {
  assert.match(hooks, /required_apps = \["erpnext", "crm"\]/);
  assert.match(install, /"EGID Client": False/);
  assert.match(install, /"EGID Verification Officer": True/);
  assert.match(install, /"EGID Brokerage Officer": True/);
  assert.match(install, /def before_install\(\)/);
  assert.match(install, /def after_install\(\)/);
});

test("bootstrap is guest-accessible and returns role-derived workflow capabilities", () => {
  assert.match(bootstrap, /@frappe\.whitelist\(allow_guest=True,\s*methods=\["GET"\]\)\s+def get_context\(\):/);
  assert.match(bootstrap, /"read_published_assets": True/);
  assert.match(bootstrap, /"submit_asset": client_only/);
  assert.match(bootstrap, /"create_inquiry": client_only/);
  assert.match(bootstrap, /"review_assets": verifier/);
  assert.match(bootstrap, /"manage_inquiries": brokerage or system_manager/);
  assert.match(bootstrap, /"review_consultation_payments": finance/);
  assert.match(bootstrap, /"approve_financial_disclosure": owner/);
  assert.match(bootstrap, /active_actor = authenticated and user != "Administrator"/);
});

test("authenticated customer inquiry endpoint does not require Desk access", () => {
  const inquiryStart = assets.indexOf("def submit_inquiry");
  const inquiry = assets.slice(inquiryStart, assets.indexOf("def review_asset(", inquiryStart));
  assert.match(inquiry, /require_egid_client\("industrial_asset_inquiry_submission"\)/);
  assert.match(inquiry, /contact_data_consent=0/);
  assert.match(inquiry, /build_contact_data_consent_snapshot/);
  assert.match(inquiry, /asset_doc\.verification_status != "Verified"/);
  assert.match(inquiry, /asset_doc\.publication_status != "Published"/);
  assert.match(inquiry, /doc\.insert\(ignore_permissions=True\)/);
});

test("DocType permissions expose staff queues and owner-scoped client inquiry reads", async () => {
  const { readFile } = await import("node:fs/promises");
  const asset = JSON.parse(await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_industrial_asset/egid_industrial_asset.json", import.meta.url), "utf8"));
  const inquiry = JSON.parse(await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_asset_inquiry/egid_asset_inquiry.json", import.meta.url), "utf8"));
  assert.ok(asset.permissions.some(p => p.role === "EGID Verification Officer" && p.permlevel === 1 && p.read && p.write));
  assert.ok(asset.permissions.some(p => p.role === "EGID Brokerage Officer" && p.permlevel === 0 && p.read));
  assert.ok(inquiry.permissions.some(p => p.role === "EGID Brokerage Officer" && p.read && p.write));
  assert.ok(inquiry.permissions.some(p => p.role === "EGID Read Only Auditor" && p.read && !p.write));
  assert.ok(inquiry.permissions.some(p => p.role === "EGID Client" && p.create && p.read && !p.write));
  for (const fieldname of ["contact_data_consent", "consent_text", "consent_timestamp", "privacy_policy_version", "consent_purpose"]) {
    assert.ok(inquiry.fields.some(field => field.fieldname === fieldname), fieldname);
  }
});

const health = await readFile(new URL("../frappe_app/egid_core/api/v1/health.py", import.meta.url), "utf8");

test("health endpoint is guest-accessible and reports readiness only after a database probe", () => {
  assert.ok(health.includes('@frappe.whitelist(allow_guest=True, methods=["GET"])'));
  assert.ok(health.includes("def get_health():"));
  assert.ok(health.includes('frappe.db.sql("SELECT 1")'));
  assert.ok(health.includes('"status": "available"'));
  assert.ok(health.includes('"database": "available"'));
  assert.ok(health.includes('"status": "unavailable"'));
  assert.ok(health.includes('frappe.local.response["http_status_code"] = 503'));
  assert.ok(!/frappe\\.conf|db\\.host|db\\.password|secret/i.test(health));
});
