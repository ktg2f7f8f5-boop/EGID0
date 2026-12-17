import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const assistant = await readFile(new URL("../frappe_app/egid_core/api/v1/assistant.py", import.meta.url), "utf8");
const operations = await readFile(new URL("../frappe_app/egid_core/api/v1/ai_operations.py", import.meta.url), "utf8");
const deskPage = await readFile(new URL("../frappe_app/egid_core/egid_core/page/egid_ai_operations/egid_ai_operations.js", import.meta.url), "utf8");
const constitution = await readFile(new URL("../docs/EGID_AI_CONSTITUTION_2026-12-12.md", import.meta.url), "utf8");

test("server-side GPT and Gemini assistant endpoints enforce internal EGID roles", () => {
  assert.match(assistant, /INTERNAL_ASSISTANT_ROLES = \{/);
  assert.match(assistant, /def _require_internal_assistant_access\(/);
  assert.equal((assistant.match(/_require_internal_assistant_access\(\)/g) || []).length, 4);
  assert.match(assistant, /assistant_access_denied/);
  const roles = assistant.match(/INTERNAL_ASSISTANT_ROLES = \{([\s\S]*?)\n\}/);
  assert.ok(roles, "internal role allowlist exists");
  assert.doesNotMatch(roles[1], /EGID Client|EGID Expert/);
});

test("AI Operations API enforces dedicated roles and keeps runtime credentials server-side", () => {
  assert.match(operations, /ALLOWED_ROLES = \{/);
  assert.match(operations, /AI_OPERATIONS_CONFLICT_ROLES = \{/);
  assert.match(operations, /def _require_operations_access\(/);
  assert.match(operations, /def _runtime_config\(/);
  assert.match(operations, /egid_agent_admin_token/);
  assert.match(operations, /egid_agent_proxy_secret/);
  assert.match(operations, /allow_redirects=False/);
  assert.match(operations, /attempts = 2 if method == "GET" else 1/);
});

test("native Frappe Desk AI Operations page calls server methods without embedding secrets", () => {
  assert.match(deskPage, /frappe\.call\(/);
  assert.match(deskPage, /egid_core\.api\.v1\.ai_operations\./);
  assert.doesNotMatch(deskPage, /EGID_AGENT_ADMIN_TOKEN|egid_agent_admin_token|Bearer\s+[A-Za-z0-9_-]+/);
});

test("AI agents remain advisory and do not become an autonomous customer or approval channel", () => {
  assert.match(constitution, /ليست قناة خدمة عملاء مستقلة/);
  assert.match(constitution, /لا يتواصلون مباشرة وباستقلال مع العملاء/);
  assert.match(constitution, /Human Review Center/);
});
