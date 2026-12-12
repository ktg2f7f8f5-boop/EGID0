import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const api = await readFile(new URL("../frappe_app/egid_core/api/v1/assets.py", import.meta.url), "utf8");

test("review queue is server-role-gated and exposes only unpublished review records", () => {
  assert.match(api, /def list_review_queue\(/);
  assert.match(api, /_require_any_role\("System Manager", "EGID Verification Officer"\)/);
  assert.match(api, /"publication_status": "Unpublished"/);
  assert.match(api, /"verification_status": verification_status/);
  assert.doesNotMatch(api.slice(api.indexOf("def list_review_queue"), api.indexOf("def list_inquiries")), /internal_notes/);
});

test("inquiry queue and workflow updates are restricted to brokerage staff or system managers", () => {
  assert.match(api, /def list_inquiries\(/);
  assert.match(api, /def update_inquiry\(/);
  const list = api.slice(api.indexOf("def list_inquiries"), api.indexOf("def update_inquiry"));
  const update = api.slice(api.indexOf("def update_inquiry"), api.indexOf("def publish_asset"));
  assert.match(list, /_require_any_role\("System Manager", "EGID Brokerage Officer"\)/);
  assert.match(update, /_require_any_role\("System Manager", "EGID Brokerage Officer"\)/);
  assert.match(update, /"New", "Under Review", "Contacted", "Closed"/);
  assert.match(update, /doc\.add_comment\("Edit"/);
});

test("public listing remains restricted to verified and published assets", () => {
  const list = api.slice(api.indexOf("def list_published"), api.indexOf("def submit_asset"));
  assert.match(list, /"verification_status": "Verified"/);
  assert.match(list, /"publication_status": "Published"/);
});

const bootstrap = await readFile(new URL("../frappe_app/egid_core/api/v1/bootstrap.py", import.meta.url), "utf8");
const health = await readFile(new URL("../frappe_app/egid_core/api/v1/health.py", import.meta.url), "utf8");
const assistant = await readFile(new URL("../frappe_app/egid_core/api/v1/assistant.py", import.meta.url), "utf8");

function assertHttpMethod(source, functionName, method, allowGuest = false) {
  const escaped = functionName.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = source.match(new RegExp("@frappe\\.whitelist\\(([^)]*)\\)\\s*def " + escaped + "\\s*\\("));
  assert.ok(match, "explicit whitelist decorator exists for " + functionName);
  assert.match(match[1], new RegExp('methods=\\["' + method + '"\\]'));
  if (allowGuest) assert.match(match[1], /allow_guest=True/);
  else assert.doesNotMatch(match[1], /allow_guest=True/);
}

test("Frappe read endpoints are GET-only and guest access is explicit", () => {
  assertHttpMethod(api, "list_published", "GET", true);
  assertHttpMethod(api, "list_review_queue", "GET");
  assertHttpMethod(api, "list_inquiries", "GET");
  assertHttpMethod(bootstrap, "get_context", "GET", true);
  assertHttpMethod(health, "get_health", "GET", true);
});

test("all Frappe state-changing asset and inquiry endpoints are POST-only", () => {
  for (const name of ["submit_asset", "submit_inquiry", "review_asset", "update_inquiry", "publish_asset", "pause_asset_publication"]) {
    assertHttpMethod(api, name, "POST");
  }
  assertHttpMethod(assistant, "ask", "POST");
});
