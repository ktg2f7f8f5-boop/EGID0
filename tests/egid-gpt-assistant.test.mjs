import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const endpoint = await readFile(new URL("../frappe_app/egid_core/api/v1/assistant.py", import.meta.url), "utf8");
const knowledge = await readFile(new URL("../frappe_app/egid_core/api/v1/assistant_knowledge.py", import.meta.url), "utf8");
const client = await readFile(new URL("../frontend/egid-frappe-client.js", import.meta.url), "utf8");
const ui = await readFile(new URL("../frontend/egid-gpt-assistant.js", import.meta.url), "utf8");
const html = await readFile(new URL("../index.html", import.meta.url), "utf8");

test("GPT assistant endpoint is POST-only and rejects guest sessions", () => {
  assert.match(endpoint, /@frappe\.whitelist\(methods=\["POST"\]\)/);
  assert.match(endpoint, /def _require_internal_assistant_access\(/);
  assert.match(endpoint, /authentication_required/);
  assert.match(endpoint, /assistant_access_denied/);
});

test("OpenAI credentials are read only from server-side configuration", () => {
  assert.match(endpoint, /frappe\.conf\.get\("openai_api_key"\)/);
  assert.match(endpoint, /os\.environ\.get\("OPENAI_API_KEY"\)/);
  assert.doesNotMatch(client, /OPENAI_API_KEY|Bearer\s+[A-Za-z0-9_-]{20,}/);
  assert.doesNotMatch(ui, /OPENAI_API_KEY|api\.openai\.com/);
});

test("assistant uses the Responses API with bounded context and no API-side conversation storage", () => {
  assert.match(endpoint, /https:\/\/api\.openai\.com\/v1\/responses/);
  assert.match(endpoint, /MAX_MESSAGE_CHARS = 4000/);
  assert.match(endpoint, /MAX_HISTORY_ITEMS = 8/);
  assert.match(endpoint, /"store": False/);
  assert.match(endpoint, /timeout=\(5, 35\)/);
});

test("assistant prompt limits EGID claims and prevents unauthorized transaction claims", () => {
  assert.match(endpoint, /Never invent EGID listings/);
  assert.match(endpoint, /Do not claim to create requests/);
  assert.match(endpoint, /Do not request passwords, API keys/);
});

test("frontend sends requests through authenticated same-origin Frappe client", () => {
  assert.match(client, /askAssistant: \(input\) => request\("egid_core\.api\.v1\.assistant\.ask", input, "POST"\)/);
  assert.match(ui, /api\.getContext\(\)/);
  assert.match(ui, /context\.authenticated/);
  assert.match(ui, /page_context: getPageContext\(\)/);
  assert.match(ui, /api\.askAssistant\(\{/);
});

test("GPT UI is loaded after the base EGID page and does not present a fake local answer as GPT", () => {
  assert.ok(html.includes("frontend/egid-assistant-hub.js"));
  assert.match(ui, /Preview only/);
  assert.match(ui, /GPT is unavailable in preview/);
  assert.doesNotMatch(ui, /Local Engine|Gemini API/);
});

test("assistant renders user and model content as text, not injected HTML", () => {
  assert.match(ui, /bubble\.textContent = escapeText\(text\)/);
  assert.doesNotMatch(ui, /insertAdjacentHTML/);
});

test("assistant receives curated bilingual EGID knowledge and page-specific guidance", () => {
  assert.match(endpoint, /from \.assistant_knowledge import .*get_assistant_knowledge/);
  assert.match(endpoint, /page = _load_page_context\(page_context\)/);
  assert.match(endpoint, /get_assistant_knowledge\(page\["language"\], page\["route"\]\)/);
  assert.match(endpoint, /ALLOWED_PAGE_ROUTES/);
  assert.match(knowledge, /EGID_KNOWLEDGE_AR/);
  assert.match(knowledge, /EGID_KNOWLEDGE_EN/);
  assert.match(knowledge, /PAGE_GUIDANCE/);
  assert.match(knowledge, /الوساطة العقارية الصناعية/);
  assert.match(knowledge, /ملف المشروع الموحد/);
  assert.match(knowledge, /لا تدّع أن كل الوحدات متاحة تشغيليًا/);
});

test("assistant frontend provides contextual page prompts and does not transmit page contents", () => {
  assert.match(ui, /Explain this page/);
  assert.match(ui, /What is my next step/);
  assert.match(ui, /What information and documents are needed/);
  assert.match(ui, /EGID_CURRENT_ROUTE/);
  assert.match(ui, /page_context: getPageContext\(\)/);
  assert.doesNotMatch(ui, /page\.textContent/);
});

test("server page context ignores user-controlled headings and accepts only allowlisted routes", () => {
  assert.match(endpoint, /route = route if isinstance\(route, str\) and route in ALLOWED_PAGE_ROUTES else ""/);
  assert.match(endpoint, /return \{"route": route, "title": "", "language": language\}/);
  assert.doesNotMatch(endpoint, /CURRENT EGID PAGE TITLE/);
});


test("assistant exposes authenticated non-secret readiness without claiming upstream connectivity", () => {
  assert.match(endpoint, /def get_status\(\):/);
  assert.match(endpoint, /def _require_internal_assistant_access\(/);
  assert.match(endpoint, /INTERNAL_ASSISTANT_ROLES = \{/);
  assert.match(endpoint, /frappe\.get_roles\(user\)/);
  assert.match(endpoint, /assistant_access_denied/);
  assert.match(endpoint, /"configured": bool\(api_key\)/);
  assert.match(endpoint, /"upstream_verified": False/);
  assert.match(endpoint, /"knowledge_version"/);
  assert.match(client, /getAssistantStatus: \(\) => request\("egid_core\.api\.v1\.assistant\.get_status"\)/);
  assert.ok(ui.includes("    refreshAssistantStatus();"), "assistant opening must run the server readiness check");
  assert.match(ui, /OpenAI connectivity is not yet verified/);
});


test("unified assistant hub provides offline local knowledge and server-backed GPT/Gemini only", async () => {
  const hub = await readFile(new URL("../frontend/egid-assistant-hub.js", import.meta.url), "utf8");
  assert.match(hub, /function localAnswer/);
  assert.match(hub, /api\.askAssistant\(payload\)/);
  assert.match(hub, /api\.askGeminiAssistant\(payload\)/);
  assert.doesNotMatch(hub, /OPENAI_API_KEY|GEMINI_API_KEY/, "provider secrets must never be embedded in the hub");
  assert.doesNotMatch(hub, /AIza[A-Za-z0-9_-]{20,}/);
  assert.match(client, /askGeminiAssistant/);
});

test("iPhone safe areas, dynamic viewport and assistant controls are included", async () => {
  const css = await readFile(new URL("../frontend/egid-mobile-polish.css", import.meta.url), "utf8");
  assert.match(css, /safe-area-inset-top/);
  assert.match(css, /safe-area-inset-bottom/);
  assert.match(css, /100dvh/);
  assert.match(css, /orientation:landscape/);
  assert.match(css, /egid-ai-compose/);
  assert.ok(html.includes("frontend/egid-mobile-polish.css"));
  assert.ok(html.includes("frontend/egid-assistant-hub.js"));
});


test("assistant knowledge is generated from the complete canonical RC7 catalog", () => {
  assert.match(knowledge, /def _reference_catalog_knowledge\(language="ar"\):/);
  assert.match(knowledge, /from egid_core\.api\.v1\.rc7_content import/);
  assert.match(knowledge, /PROJECT_STAGES, SERVICE_CATEGORIES/);
  assert.match(knowledge, /GUIDE_SECTIONS/);
  assert.match(knowledge, /EGID TOP-LEVEL SECTIONS \(9\)/);
  assert.match(knowledge, /OPTIONAL_STAGES/);
  assert.match(knowledge, /OPERATING_WORKFLOWS/);
  assert.match(knowledge, /PROJECT STAGES \(13\)/);
  assert.match(knowledge, /OPTIONAL PROJECT EXTENSIONS \(5\)/);
  assert.match(knowledge, /SERVICE CATEGORIES \(13\)/);
  assert.match(knowledge, /OPERATING WORKFLOWS \(7\)/);
  assert.match(knowledge, /Reference durations,/);
  assert.match(knowledge, /def _navigation_guidance\(language="ar"\):/);
  assert.match(knowledge, /V29-INSPIRED NAVIGATION RULES/);
  assert.match(knowledge, /EGID_KNOWLEDGE_VERSION = "2026-12-13\.2"/);
});

test("assistant navigation guidance covers every V16 route and preserves customer role boundaries", () => {
  for (const route of ["home", "opps", "asset", "addAsset", "services", "project", "workspace", "consult", "lic", "admin", "experts", "export", "comms", "settings", "finance", "brokerage", "requests"]) {
    assert.match(endpoint, new RegExp('"'+route+'"'));
  }
  assert.match(knowledge, /لا تعرض مداخل الإدارة للعميل/);
  assert.match(knowledge, /avoid dead ends/);
});


test("internal assistant receives a bounded live snapshot from public Frappe projections", () => {
  assert.match(endpoint, /def _live_public_catalog_context\(message\):/);
  assert.match(endpoint, /from \.assets import list_published/);
  assert.match(endpoint, /from \.rc7_catalog import get_published_service_catalog/);
  assert.match(endpoint, /LIVE PUBLIC Frappe CATALOG SNAPSHOT/);
  assert.match(endpoint, /published_available_services/);
  assert.match(endpoint, /published_verified_opportunities/);
  assert.match(endpoint, /live_catalog = _live_public_catalog_context\(message\)/);
  assert.match(endpoint, /Do not infer private records or unpublished service availability/);
});
