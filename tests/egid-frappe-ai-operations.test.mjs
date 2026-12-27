import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const api = await readFile(new URL("../frappe_app/egid_core/api/v1/ai_operations.py", import.meta.url), "utf8");
const page = await readFile(new URL("../frappe_app/egid_core/egid_core/page/egid_ai_operations/egid_ai_operations.js", import.meta.url), "utf8");

test("AI operations bridge is restricted to dedicated internal roles", () => {
  assert.match(api, /ALLOWED_ROLES = \{"System Manager", "EGID AI Operations Manager", "EGID AI Agent Supervisor"\}/);
  assert.match(api, /AI_OPERATIONS_CONFLICT_ROLES = \{/);
  assert.match(api, /def _require_operations_access\(/);
  assert.match(api, /def _require_manager_admin\(/);
  assert.match(api, /user != "Guest"/);
});

test("runtime credentials remain in private Frappe configuration and requests are signed", () => {
  assert.match(api, /config\.get\("egid_agent_admin_token"\)/);
  assert.match(api, /config\.get\("egid_agent_proxy_secret"\)/);
  assert.match(api, /X-EGID-Signature/);
  assert.match(api, /X-EGID-Nonce/);
  assert.match(api, /allow_redirects=False/);
  assert.match(api, /attempts = 2 if method == "GET" else 1/);
});

test("human review decisions are bounded and mutating requests are not retried", () => {
  assert.match(api, /decision not in \{"confirm", "return", "escalate"\}/);
  assert.match(api, /def review_agent_task\(/);
  assert.match(api, /def assign_agent_manager\(/);
  assert.match(api, /attempts = 2 if method == "GET" else 1/);
  assert.match(page, /review_agent_task/);
  assert.match(page, /assign_agent_manager/);
});

test("native Frappe Desk page uses server methods and never embeds runtime secrets", () => {
  assert.match(page, /frappe\.call\(/);
  assert.match(page, /egid_core\.api\.v1\.ai_operations\./);
  assert.doesNotMatch(page, /egid_agent_admin_token|egid_agent_proxy_secret|EGID_AGENT_ADMIN_TOKEN|Bearer\s+[A-Za-z0-9_-]+/);
});

test("the Desk page calls every method with the request type the server accepts", () => {
  const rule = new RegExp(page.match(/const type = \/(.+?)\/\.test\(method\) \? "POST" : "GET"/)[1]);
  const methods = [...api.matchAll(/@frappe\.whitelist\(methods=\["(GET|POST)"\]\)\ndef (\w+)/g)];
  assert.ok(methods.length >= 9);
  for (const [, type, name] of methods) assert.equal(rule.test(name) ? "POST" : "GET", type, name);
});
