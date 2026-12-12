import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const api = await readFile(new URL("../frappe_app/egid_core/api/v1/ai_operations.py", import.meta.url), "utf8");
const page = await readFile(new URL("../frappe_app/egid_core/egid_core/page/egid_ai_operations/egid_ai_operations.js", import.meta.url), "utf8");
const runtime = await readFile(new URL("../agent-runtime/src/egid_agents/api.py", import.meta.url), "utf8");
const worker = await readFile(new URL("../agent-runtime/src/egid_agents/worker.py", import.meta.url), "utf8");
const client = await readFile(new URL("../frontend/egid-frappe-client.js", import.meta.url), "utf8");

test("AI operations Frappe bridge is restricted to authenticated operations roles", () => {
  assert.match(api, /ALLOWED_ROLES = \{"System Manager", "EGID AI Operations Manager", "EGID AI Agent Supervisor"\}/);
  assert.match(api, /def _require_operations_access\(/);
  assert.match(api, /def _require_manager_admin\(/);
  assert.match(api, /frappe\.session\.user == "Guest"/);
  assert.match(api, /def _runtime_config\(/);
  assert.match(api, /config\.get\("egid_agent_admin_token"\)/);
  assert.match(api, /config\.get\("egid_agent_proxy_secret"\)/);
  assert.doesNotMatch(page, /egid_agent_admin_token|egid_agent_proxy_secret|EGID_AGENT_ADMIN_TOKEN/);
});

test("human manager history is read-only and proxied through the private runtime", () => {
  assert.match(api, /@frappe\.whitelist\(methods=\["GET"\]\)\s+def get_agent_supervision_history\(/);
  assert.match(api, /\/v1\/ops\/agents\//);
  assert.match(api, /supervision\/history/);
  assert.match(page, /function showAgentHistory\(agent\)/);
  assert.match(page, /get_agent_supervision_history/);
  assert.match(page, /Assignment history/);
  assert.match(page, /esc\(event\.reason\)/);
  assert.match(runtime, /@app\.get\("\/v1\/ops\/agents\/\{agent_id\}\/supervision\/history"\)/);
  assert.match(runtime, /async def get_agent_supervision_history\(agent_id: str, principal: str = Depends\(require_human_admin\)\)/);
  assert.match(runtime, /Agent supervision history is restricted to its assigned manager/);
});

test("human review decisions remain explicitly bounded and externally non-executing", () => {
  assert.match(api, /decision not in \{"confirm", "return", "escalate"\}/);
  assert.match(api, /def review_agent_task\(/);
  assert.match(runtime, /"external_actions_enabled": False/);
  assert.match(runtime, /"human_decision_required_for_next_step": True/);
  assert.match(page, /function reviewTask\(task, decision\)/);
});


test("human reviewers can retrieve checksum-verified execution evidence within their task scope", () => {
  assert.match(api, /def get_agent_task_execution_results\(task_id\)/);
  assert.match(api, /execution-results/);
  assert.match(runtime, /@app\.get\("\/v1\/ops\/tasks\/\{task_id\}\/execution-results"\)/);
  assert.match(runtime, /if not _can_view_task\(reviewer, task\)/);
  assert.match(runtime, /Execution evidence is restricted to the assigned manager/);
  assert.match(worker, /def execution_results_for_task\(task_id\)/);
  assert.match(worker, /integrity_verified/);
  assert.match(worker, /hashlib\.sha256/);
  assert.match(client, /getAgentTaskExecutionResults/);
  assert.match(page, /function showTaskEvidence\(task\)/);
  assert.match(page, /View execution evidence/);
  assert.match(page, /function renderReviewHistory\(events\)/);
  assert.match(page, /Recent review history/);
  assert.match(page, /event\.actor_id/);
  assert.match(page, /event\.occurred_at/);
  assert.match(page, /Integrity check failed/);
});

test("private runtime bridge blocks redirects so service credentials cannot be forwarded", () => {
  assert.match(api, /allow_redirects=False/);
  assert.match(api, /unexpected redirect/);
});

test("private runtime bridge retries only idempotent GET requests and never replays POST mutations", () => {
  assert.match(api, /attempts = 2 if method == "GET" else 1/);
  assert.match(api, /Mutating POST requests are never replayed automatically/);
  assert.match(api, /time\.sleep\(0\.25 \* \(attempt \+ 1\)\)/);
});

test("private runtime bridge preserves authorization and availability error classes", () => {
  assert.match(api, /status in \(401, 403\)[\s\S]*?frappe\.PermissionError/);
  assert.match(api, /status == 429 or status >= 500[\s\S]*?frappe\.NetworkError/);
  assert.match(api, /returned an invalid response/);
});

test("private runtime bridge rejects valid JSON with an unexpected non-object shape", () => {
  assert.match(api, /if not isinstance\(data, dict\):[\s\S]*?unexpected JSON shape[\s\S]*?returned an invalid response/);
});

test("private runtime bridge signs the exact prepared target, method, principal and body digest", () => {
  assert.match(api, /request_target = prepared\.path_url/);
  assert.match(api, /body_digest = hashlib\.sha256\(body\)\.hexdigest\(\)/);
  assert.match(api, /message = f"\{timestamp\}:\{nonce\}:\{principal\}:\{method\}:\{request_target\}:\{body_digest\}"/);
  assert.match(api, /"X-EGID-Principal": principal/);
  assert.match(api, /"X-EGID-Timestamp": timestamp/);
  assert.match(api, /"X-EGID-Signature": hmac\.new\(secret\.encode\(\), message\.encode\(\), hashlib\.sha256\)\.hexdigest\(\)/);
  assert.match(api, /"X-EGID-Nonce": nonce/);
});

test("private runtime bridge URL-encodes path identifiers before signing and sending", () => {
  assert.match(api, /from urllib\.parse import quote/);
  assert.match(api, /quote\(agent_id, safe=""\)/);
  assert.match(api, /quote\(task_id, safe=""\)/);
});

test("privileged manager assignment is checked in Frappe before proxying", () => {
  const assign = api.slice(api.indexOf("def assign_agent_manager"), api.indexOf("def get_agent_task_execution_results"));
  assert.match(assign, /_require_manager_admin\(\)/);
  assert.match(assign, /frappe\.db\.get_value\("User", user, "enabled"\)/);
  assert.match(assign, /frappe\.get_roles\(user\)/);
  assert.match(assign, /approved EGID human-supervisor role/);
});
