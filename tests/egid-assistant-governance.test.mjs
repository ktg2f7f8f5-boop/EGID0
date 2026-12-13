import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const endpoint = await readFile(new URL("../frappe_app/egid_core/api/v1/assistant.py", import.meta.url), "utf8");
const hub = await readFile(new URL("../frontend/egid-assistant-hub.js", import.meta.url), "utf8");
const constitution = await readFile(new URL("../docs/EGID_AI_CONSTITUTION_2026-12-12.md", import.meta.url), "utf8");

test("GPT and Gemini endpoints enforce the internal EGID role boundary", () => {
  assert.match(endpoint, /INTERNAL_ASSISTANT_ROLES = \{/);
  assert.match(endpoint, /def _require_internal_assistant_access\(/);
  assert.equal((endpoint.match(/_require_internal_assistant_access\(\)/g) || []).length, 4);
  assert.match(endpoint, /assistant_access_denied/);
  const roles = endpoint.match(/INTERNAL_ASSISTANT_ROLES = \{([\s\S]*?)\n\}/);
  assert.ok(roles, "internal role allowlist exists");
  assert.doesNotMatch(roles[1], /EGID Client|EGID Expert/);
});

test("live assistant UI fails closed unless Frappe confirms an internal staff role", () => {
  assert.match(hub, /async function open\(\)/);
  assert.match(hub, /if \(!basePath \|\| !window\.EGIDFrappeClient\)/);
  assert.match(hub, /المساعد الداخلي غير متاح في المعاينة العامة/);
  assert.match(hub, /api\.getContext\(\)/);
  assert.match(hub, /context\.authenticated/);
  assert.match(hub, /context\.egid_roles/);
  assert.match(hub, /تعذر التحقق من صلاحيات الحساب/);
  assert.match(hub, /This tool is restricted to authorized EGID staff and reviewers/);
});

test("assistant page context route keys match the server allowlist", () => {
  const routes = hub.match(/const routeTitles = \{([\s\S]*?)\n  \};/);
  assert.ok(routes, "assistant route title registry exists");
  const uiRoutes = [...routes[1].matchAll(/(?:^|,)\s*([A-Za-z][A-Za-z0-9]*)\s*:/g)].map(match => match[1]).sort();
  const server = endpoint.match(/ALLOWED_PAGE_ROUTES = \{([^}]+)\}/);
  assert.ok(server, "server route allowlist exists");
  const serverRoutes = [...server[1].matchAll(/"([A-Za-z][A-Za-z0-9]*)"/g)].map(match => match[1]).sort();
  assert.deepEqual(uiRoutes, serverRoutes);
});

test("the internal AI layer is not a customer-facing or autonomous approval channel", () => {
  assert.match(constitution, /ليست قناة خدمة عملاء مستقلة/);
  assert.match(constitution, /لا يتواصلون مباشرة وباستقلال مع العملاء/);
  assert.match(constitution, /Human Review Center/);
});
