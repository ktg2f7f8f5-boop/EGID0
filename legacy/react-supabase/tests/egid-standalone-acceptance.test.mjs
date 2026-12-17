import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const html = await readFile(new URL("../index.html", import.meta.url), "utf8");
const workflow = await readFile(new URL("../frontend/egid-frappe-workflows.js", import.meta.url), "utf8");
const frappeClient = await readFile(new URL("../frontend/egid-frappe-client.js", import.meta.url), "utf8");
const hub = await readFile(new URL("../frontend/egid-assistant-hub.js", import.meta.url), "utf8");
const publishGuide = await readFile(new URL("../README_PUBLISH.md", import.meta.url), "utf8");

function functionBody(source, name) {
  const start = source.indexOf("function " + name + "(");
  assert.notEqual(start, -1, "function exists: " + name);
  const next = source.indexOf("\nfunction ", start + 10);
  return source.slice(start, next < 0 ? undefined : next);
}

test("standalone page has explicit bilingual direction switching and rerenders active surfaces", () => {
  const body = functionBody(html, "toggleLang");
  assert.match(body, /LANG\s*=\s*LANG\s*===\s*[\x27"]ar[\x27"]\s*\?\s*[\x27"]en[\x27"]\s*:\s*[\x27"]ar[\x27"]/);
  assert.match(body, /r\.lang\s*=\s*LANG/);
  assert.match(body, /r\.dir\s*=\s*LANG\s*===\s*[\x27"]ar[\x27"]\s*\?\s*[\x27"]rtl[\x27"]\s*:\s*[\x27"]ltr[\x27"]/);
  for (const call of ["closeAll()", "renderTabs()", "buildDrawer()", "rerender()", "chrome()", "egid:languagechange"]) assert.ok(body.includes(call), "language change handles " + call);
  assert.match(html, /langBtn[\x27"]\)\.onclick\s*=\s*toggleLang/);
});

test("route changes remove the previous page instead of stacking translucent screens", () => {
  const marker = html.indexOf("Zero-race render()");
  const start = html.indexOf("render = function(name, arg, push) {", marker);
  assert.notEqual(start, -1);
  const end = html.indexOf("\n};", start) + 3;
  const body = html.slice(start, end);
  assert.ok(body.includes("while (m.firstElementChild) m.firstElementChild.remove();"));
  assert.ok(!body.includes("classList.add('under')"));
  assert.ok(body.includes("el.className = 'page'"));
});

test("theme switching changes the root theme and refreshes the visible page", () => {
  const body = functionBody(html, "toggleTheme");
  assert.match(body, /dataset\.theme\s*===\s*[\x27"]dark[\x27"]/);
  assert.match(body, /dataset\.theme\s*=\s*r\.dataset\.theme\s*===\s*[\x27"]dark[\x27"]\s*\?\s*[\x27"]light[\x27"]\s*:\s*[\x27"]dark[\x27"]/);
  assert.match(html, /themeBtn[\x27"]\)\.onclick\s*=\s*\(\)\s*=>\s*\{\s*toggleTheme\(\);\s*rerender\(\)/);
});

test("standalone route renderer includes all declared operational views", () => {
  const start = html.indexOf("function view(name");
  assert.notEqual(start, -1);
  const end = html.indexOf("\nfunction ", start + 20);
  const body = html.slice(start, end < 0 ? undefined : end);
  const required = ["home","opps","opp","services","svc","consult","lic","projects","stage","deal","workspace","rooms","room","fin","supply","comms","hr","export","admin","acc","settings","calc","more","map"];
  for (const route of required) assert.ok(body.includes(String.fromCharCode(39) + route + String.fromCharCode(39)) || body.includes(String.fromCharCode(34) + route + String.fromCharCode(34)), "route has a renderer: " + route);
  assert.match(body, /class="lock"/, "unknown routes have a locked fallback");
});

test("guest can browse the supply directory in read-only mode", () => {
  const drawer = functionBody(html, "buildDrawer");
  const guest = html.match(/guest:\s*\{[^}]+\}/)?.[0] || "";
  assert.ok(guest.includes("'supply'"), "guest role can view supply");
  assert.ok(drawer.includes("'supply'"), "supply is exposed in the drawer");
  assert.match(html, /canSubmit:\s*false/);
});

test("navigation checks the current role before rendering a route", () => {
  const body = functionBody(html, "go");
  assert.match(body, /if\s*\(!canSee\(viewName\)\)/);
  assert.match(body, /render\(viewName,\s*arg,\s*push\)/);
  assert.match(html, /const ROLE_MATRIX\s*=\s*\{/);
});

test("live Frappe workflows fail closed when backend is absent and use server context when enabled", () => {
  assert.match(html, /window\.EGID_API_BASE\s*=\s*window\.EGID_API_BASE\s*\|\|\s*[\x27"][\x27"]/);
  assert.match(workflow, /if\s*\(!configured\(\)\)\s*return\s*null/);
  assert.match(workflow, /ctx\.authenticated/);
  assert.match(workflow, /ctx\.capabilities/);
  assert.match(frappeClient, /X-Frappe-CSRF-Token/);
  assert.match(frappeClient, /Missing Frappe CSRF token/);
  assert.match(workflow, /data-egid-review/);
  assert.match(workflow, /data-egid-publish/);
  assert.match(workflow, /data-egid-iq-update/);
});

test("backend status badge refreshes its translated label after language switching", () => {
  assert.ok(html.includes('document.addEventListener("egid:languagechange"'));
  assert.ok(html.includes("badge.textContent = labels[lang][state]"));
});

test("assistant offers local, GPT and Gemini modes while keeping secrets out of browser code", () => {
  assert.match(hub, /local/);
  assert.match(hub, /gemini/);
  assert.match(hub, /openai|gpt/i);
  assert.match(hub, /askGeminiAssistant/);
  assert.match(hub, /askAssistant/);
  assert.doesNotMatch(hub, /AIza[0-9A-Za-z_-]{20,}|sk-[A-Za-z0-9]{20,}/);
});

test("publishing guidance matches the actual standalone Pages entry point and states preview limits", () => {
  assert.match(publishGuide, /index\.html/);
  assert.match(publishGuide, /Standalone preview/);
  assert.match(publishGuide, /React\/Vite application/);
  assert.match(publishGuide, /EGID_API_BASE/);
  assert.match(publishGuide, /ليست/);
  assert.doesNotMatch(publishGuide, /استبدل ملف.*pages-preview\.yml/);
});
 
test("service worker forces update checks, activates new shell and removes obsolete caches", async () => {
  const sw = await readFile(new URL("../sw.js", import.meta.url), "utf8");
  assert.match(sw, /const CACHE_VERSION\s*=\s*['"]egid-v\d+-[a-z0-9-]+['"]/i);
  assert.match(sw, /self\.skipWaiting\(\)/);
  assert.match(sw, /self\.clients\.claim\(\)/);
  assert.match(sw, /key\.startsWith\(CACHE_PREFIX\)\s*&&\s*key\s*!==\s*CACHE_VERSION/);
  assert.doesNotMatch(sw, /keys\.filter\(\(key\)\s*=>\s*key\s*!==\s*CACHE_VERSION\)/);
  assert.match(html, /register\(['"]sw\.js['"],\s*\{\s*updateViaCache:\s*['"]none['"]\s*\}\)/);
  assert.match(html, /registration\.update\(\)/);
  assert.match(html, /hadController/);
  assert.match(html, /controllerchange/);
});

test("Arabic and Latin Cairo WOFF2 subsets are bundled locally and precached for offline use", async () => {
  const mobileCss = await readFile(new URL("../frontend/egid-mobile-polish.css", import.meta.url), "utf8");
  const sw = await readFile(new URL("../sw.js", import.meta.url), "utf8");
  const subsets = ["arabic-400", "latin-400", "latin-ext-400", "arabic-700", "latin-700", "latin-ext-700"];
  for (const subset of subsets) {
    const file = "../fonts/cairo-" + subset + "-normal.woff2";
    const font = await readFile(new URL(file, import.meta.url));
    assert.ok(font.byteLength > 1000, "font asset exists: " + file);
    assert.ok(sw.includes("'./fonts/cairo-" + subset + "-normal.woff2'"), "font is precached: " + subset);
  }
  assert.equal((mobileCss.match(/@font-face/g) || []).length, 6);
  assert.ok(mobileCss.includes("font-family:'Cairo'"));
  assert.ok(mobileCss.includes("format('woff2')"));
  assert.ok(mobileCss.includes("unicode-range:U+0600-06FF"));
  assert.ok(mobileCss.includes("'Geeza Pro','Tahoma','Segoe UI',Arial,sans-serif"));
  assert.ok(!html.includes("fonts.googleapis.com"));
});
