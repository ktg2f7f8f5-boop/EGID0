import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const html = await readFile(new URL("../index.html", import.meta.url), "utf8");
const manifest = JSON.parse(await readFile(new URL("../manifest.webmanifest", import.meta.url), "utf8"));
const serviceWorker = await readFile(new URL("../sw.js", import.meta.url), "utf8");

test("EGID prototype keeps Arabic RTL and mobile viewport foundations", () => {
  assert.match(html, /<html[^>]*lang="ar"/i);
  assert.match(html, /<html[^>]*dir="rtl"/i);
  assert.match(html, /name="viewport"[^>]*viewport-fit=cover/i);
  assert.match(html, /data-theme="dark"/i);
});

test("EGID prototype includes both theme tokens and location actions", () => {
  assert.match(html, /data-theme="light"/i);
  assert.match(html, /id="na-location-address"/);
  assert.match(html, /id="na-location-url"/);
  assert.match(html, /data-map-copy/);
  assert.match(html, /Location not provided|الموقع غير متاح|لم يتم تحديد الموقع/i);
});

test("all inline scripts parse without syntax errors", () => {
  const scripts = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)]
    .filter((match) => !/\bsrc\s*=/.test(match[1]))
    .map((match) => match[2].trim())
    .filter(Boolean);
  assert.ok(scripts.length > 0, "expected at least one inline script");
  for (const [index, source] of scripts.entries()) {
    assert.doesNotThrow(() => new Function(source), "inline script " + (index + 1) + " should parse");
  }
});

test("PWA manifest icons resolve to files at the published root", async () => {
  assert.ok(Array.isArray(manifest.icons) && manifest.icons.length >= 3);
  for (const icon of manifest.icons) {
    assert.match(icon.src, /^\.\//, "icon paths should be relative to the Pages subpath");
    await readFile(new URL("../" + icon.src.replace(/^\.\//, ""), import.meta.url));
  }
});

test("service-worker shell only precaches existing root-relative files", async () => {
  const match = serviceWorker.match(/const SHELL = \[([\s\S]*?)\];/);
  assert.ok(match, "expected a static app-shell cache list");
  const paths = [...match[1].matchAll(/'([^']+)'/g)].map((entry) => entry[1]);
  assert.ok(paths.includes("./manifest.webmanifest"));
  assert.ok(paths.includes("./icon-192.png"));
  assert.ok(paths.includes("./icon-512.png"));
  for (const path of paths.filter((value) => value !== "./")) {
    await readFile(new URL("../" + path.replace(/^\.\//, ""), import.meta.url));
  }
});


test("owner console clearly identifies local preview mode and non-production actions", () => {
  assert.match(html, /وضع المعاينة — ليس اعتماداً إنتاجياً/);
  assert.match(html, /إجراءات الاعتماد والرفض والتعديلات لا تُعد قرارات فعلية/);
  assert.match(html, /هذه معاينة محلية لواجهة الإدارة فقط/);
  assert.match(html, /لا توجد مصادقة مالك حقيقية/);
  assert.match(html, /window\.openPreviewAdminConsole/);
  assert.doesNotMatch(html, /OWNER_(?:EMAIL_)?(?:PASS_)?HASH\s*=/);
  assert.doesNotMatch(html, /sha256Hex\(pw\)|sha256Hex\(pin\)/);
});


test("owner console includes a clearly disconnected human-supervision and agent-review panel", () => {
  assert.match(html, /AI Agents & Human Review|الوكلاء والمراجعة البشرية/);
  assert.match(html, /not_connected/);
  assert.match(html, /disabled_by_default/);
  assert.match(html, /human_approval_required/);
  assert.match(html, /Direct manager|المدير المباشر/);
  assert.match(html, /GET \/v1\/ops\/reviews\/human-queue/);
});


test("published standalone entry point resolves and pre-caches every first-party runtime asset", async () => {
  const localScripts = [...html.matchAll(/<script\b[^>]*src=["']([^"']+)["'][^>]*>/gi)]
    .map(match => match[1])
    .filter(path => !/^(?:[a-z]+:|\/\/)/i.test(path));
  const localStyles = [...html.matchAll(/<link\b(?=[^>]*rel=["']stylesheet["'])[^>]*href=["']([^"']+)["'][^>]*>/gi)]
    .map(match => match[1])
    .filter(path => !/^(?:[a-z]+:|\/\/)/i.test(path));
  assert.ok(localScripts.length >= 4, "expected the four first-party runtime scripts");
  assert.ok(localStyles.includes("frontend/egid-mobile-polish.css"));
  for (const asset of [...localScripts, ...localStyles]) {
    await readFile(new URL("../" + asset.replace(/^\.\//, ""), import.meta.url));
  }

  const shell = serviceWorker.match(/const SHELL = \[([\s\S]*?)\];/);
  assert.ok(shell, "expected a static app-shell cache list");
  const cachedPaths = [...shell[1].matchAll(/'([^']+)'/g)].map(match => match[1]);
  for (const asset of [...localScripts, ...localStyles]) {
    assert.ok(cachedPaths.includes("./" + asset.replace(/^\.\//, "")), "offline shell must cache " + asset);
  }
});


test("every static inline click handler resolves to a first-party runtime function", async () => {
  const runtimePaths = [
    "frontend/egid-frappe-client.js",
    "frontend/egid-frappe-workflows.js",
    "frontend/egid-gpt-assistant.js",
    "frontend/egid-assistant-hub.js",
  ];
  const runtime = [html, ...await Promise.all(runtimePaths.map(path =>
    readFile(new URL("../" + path, import.meta.url), "utf8")
  ))].join("\\n");
  const handlers = [...html.matchAll(/\\bonclick\\s*=\\s*["']\\s*([A-Za-z_$][\\w$]*)\\s*\\(/gi)]
    .map(match => match[1]);
  assert.ok(handlers.length > 0, "expected interactive controls");
  for (const name of new Set(handlers)) {
    const escaped = name.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\\\$&");
    const declaration = new RegExp("(?:function\\\\s+" + escaped + "\\\\s*\\\\(|window\\\\." + escaped + "\\\\s*=)");
    assert.match(runtime, declaration, "click handler must resolve: " + name);
  }
});
