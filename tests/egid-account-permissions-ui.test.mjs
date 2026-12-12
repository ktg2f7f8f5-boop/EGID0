import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const client = await readFile(new URL("../frontend/egid-frappe-client.js", import.meta.url), "utf8");
const workflows = await readFile(new URL("../frontend/egid-frappe-workflows.js", import.meta.url), "utf8");
const bootstrap = await readFile(new URL("../frappe_app/egid_core/api/v1/bootstrap.py", import.meta.url), "utf8");
const html = await readFile(new URL("../index.html", import.meta.url), "utf8");

test("account permissions UI is backed by the authenticated Frappe context, not local role switching", () => {
  assert.match(client, /getContext:\s*\(\)\s*=>\s*request\("egid_core\.api\.v1\.bootstrap\.get_context"\)/);
  assert.match(workflows, /function openPermissionPanel\(/);
  assert.match(workflows, /getContext\(true\)/);
  assert.match(workflows, /ctx\.egid_roles/);
  assert.match(workflows, /ctx\.permission_matrix/);
  assert.match(workflows, /ctx\.capabilities/);
  assert.match(workflows, /Frappe is not connected/);
  assert.match(workflows, /not a Frappe role/);
  assert.match(workflows, /egidAccountPermissions/);
  assert.match(workflows, /function liveCanSee\(/);
  assert.match(workflows, /LIVE_ROUTE_CAPABILITIES/);
  assert.match(workflows, /#btn-switch-auth/);
  assert.match(workflows, /#btn-owner-login/);
  assert.match(workflows, /applyLiveNavigation\(lastContext\)/);
  assert.match(html, /id="sheetBody"/);
});

test("bootstrap returns real Frappe role and DocType permission information", () => {
  assert.match(bootstrap, /frappe\.get_roles\(user\)/);
  assert.match(bootstrap, /frappe\.has_permission\(doctype, ptype=action, user=user\)/);
  assert.match(bootstrap, /"permission_matrix": permission_matrix/);
  assert.match(bootstrap, /"submit", "cancel"/);
  assert.ok(workflows.includes("<th>S</th><th>X</th>"));
  assert.match(bootstrap, /"egid_roles": \[role for role in roles/);
});
