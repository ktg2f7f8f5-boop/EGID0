import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const html = await readFile(new URL("../index.html", import.meta.url), "utf8");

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
