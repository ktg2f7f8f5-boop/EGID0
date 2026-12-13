import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const html = await readFile(new URL("../index.html", import.meta.url), "utf8");
const css = await readFile(new URL("../frontend/egid-mobile-polish.css", import.meta.url), "utf8");
const assistant = await readFile(new URL("../frontend/egid-assistant-hub.js", import.meta.url), "utf8");
const knowledge = await readFile(new URL("../frappe_app/egid_core/api/v1/assistant_knowledge.py", import.meta.url), "utf8");

test("mobile layout protects safe areas, dynamic viewport and horizontal overflow", () => {
  assert.match(html, /viewport-fit=cover/);
  assert.match(html, /frontend\/egid-mobile-polish\.css/);
  assert.match(css, /safe-area-inset-top/);
  assert.match(css, /safe-area-inset-bottom/);
  assert.match(css, /100dvh/);
  assert.match(css, /overflow-x:hidden/);
  assert.match(css, /overscroll-behavior:contain/);
  assert.match(css, /scrollbar-gutter:stable/);
  assert.match(css, /overflow-anchor:none/);
});

test("layout has compact landscape and responsive narrow-screen rules", () => {
  assert.match(css, /orientation:landscape/);
  assert.match(css, /max-width:390px/);
  assert.match(css, /grid-template-columns:minmax\(0,1fr\)/);
});

test("motion preferences disable animation and transitions that can cause visual jitter", () => {
  assert.match(css, /prefers-reduced-motion:\s*reduce/);
  assert.match(css, /animation-duration:\.01ms!important/);
  assert.match(css, /transition-duration:\.01ms!important/);
});

test("assistant hub routes provider requests through authenticated EGID and never exposes API secrets", () => {
  assert.match(assistant, /async function getClient\(\)/);
  assert.match(assistant, /api\.getContext\(\)/);
  assert.match(assistant, /context\.authenticated/);
  assert.match(assistant, /api\.askAssistant\(payload\)/);
  assert.match(assistant, /api\.askGeminiAssistant\(payload\)/);
  assert.doesNotMatch(assistant, /OPENAI_API_KEY|GEMINI_API_KEY|api\.openai\.com|generativelanguage\.googleapis\.com/);
});

test("current navigation route is passed to the assistant through an allowlisted route map", async () => {
  const page = await readFile(new URL("../index.html", import.meta.url), "utf8");
  assert.match(page, /window\.EGID_CURRENT_ROUTE = assistantRouteMap\[viewName\] \|\| ""/);
  assert.match(assistant, /const route = typeof window\.EGID_CURRENT_ROUTE === "string"/);
});

test("offline EGID assistant explains consultations, commissions, consent and lifecycle without inventing live records", () => {
  assert.match(assistant, /The assistant must not state a universal brokerage commission/);
  assert.match(assistant, /مرجع التحويل البنكي كنص مرجعي فقط/);
  assert.match(assistant, /Egypt Personal Data Protection Law 151\/2020/);
  assert.match(assistant, /Verify the current stage from the project record/);
});

test("legacy fixed commission, tax and browser-key assistant paths are absent from the preview", () => {
  assert.doesNotMatch(html, /2\.5%|0\.5 Month|0\.5mo|نصف شهر/);
  assert.doesNotMatch(html, /btn-gen-inv|gem-key-in|apiKey:\s*sKey/);
  assert.doesNotMatch(html, /30%–50%/);
});

test("all inline scripts in the standalone EGID page parse without syntax errors", () => {
  const scripts = [...html.matchAll(/<script\b(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi)]
    .map(match => match[1])
    .filter(source => source.trim());
  assert.ok(scripts.length > 0, "standalone page should contain its application scripts");
  for (let i = 0; i < scripts.length; i += 1) {
    assert.doesNotThrow(() => new Function(scripts[i]), `inline script ${i + 1} should parse`);
  }
});

test("assistant history is bounded to prevent unbounded tab memory growth", () => {
  assert.match(assistant, /MAX_LOCAL_HISTORY_ITEMS = 40/);
  assert.match(assistant, /history\.splice\(0, history\.length - MAX_LOCAL_HISTORY_ITEMS\)/);
  assert.match(assistant, /if \(busy\) return/);
  assert.match(assistant, /finally \{/);
});

test("assistant knowledge is versioned and contains EGID's lifecycle, consent, payment and AI governance rules", () => {
  assert.match(knowledge, /EGID_KNOWLEDGE_VERSION = "2026-12-13\\.1"/);
  assert.match(knowledge, /المعمارية وحدود التشغيل المعتمدة/);
  assert.match(knowledge, /موافقة العميل الصريحة/);
  assert.match(knowledge, /مرجع التحويل البنكي نص توضيحي وليس إثبات دفع/);
  assert.match(knowledge, /لا يملكون اعتمادًا أو نشرًا أو إسنادًا أو دفعًا/);
  assert.match(knowledge, /Approved architecture and operational boundaries/);
});

test("all multiline fields stay within their forms and scroll after reaching a bounded height", () => {
  assert.match(css, /max-height:min\(32dvh,220px\)/);
  assert.match(css, /overflow-y:auto/);
  assert.match(css, /overflow-wrap:anywhere/);
  assert.match(css, /\.sheet-body, \.dialog-body/);
  assert.match(css, /max-height:calc\(100dvh/);
  assert.match(css, /:focus-visible/);
});
