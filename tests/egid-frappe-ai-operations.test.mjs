import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const api = await readFile(new URL("../frappe_app/egid_core/api/v1/ai_operations.py", import.meta.url), "utf8");
const page = await readFile(new URL("../frappe_app/egid_core/egid_core/page/egid_ai_operations/egid_ai_operations.js", import.meta.url), "utf8");
const runtime = await readFile(new URL("../agent-runtime/src/egid_agents/api.py", import.meta.url), "utf8");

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
