import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const serviceWorker = await readFile(new URL("../sw.js", import.meta.url), "utf8");

test("PWA shell cache version is bumped for the customer-guide and navigation release", () => {
  const match = serviceWorker.match(/const CACHE_VERSION = '([^']+)'/);
  assert.ok(match, "expected a versioned service-worker cache");
  assert.equal(match[1], "egid-v29-customer-guide-navigation-20261213");
  assert.match(serviceWorker, /new Request\(path, \{ cache: 'reload' \}\)/);
  assert.match(serviceWorker, /fetch\(new Request\(request, \{ cache: 'no-store' \}\)\)/);
});

test("service worker removes only previous EGID shell caches after activation", () => {
  assert.match(serviceWorker, /key\.startsWith\(CACHE_PREFIX\) && key !== CACHE_VERSION/);
  assert.match(serviceWorker, /caches\.delete\(key\)/);
  assert.match(serviceWorker, /self\.clients\.claim\(\)/);
  assert.doesNotMatch(serviceWorker, /keys\.filter\(\(key\) => key !== CACHE_VERSION\)/);
});

test("new shell version installs map, mobile, assistant and navigation assets", () => {
  const shell = serviceWorker.match(/const SHELL = \[([\s\S]*?)\];/);
  assert.ok(shell, "expected a static app-shell cache list");
  const paths = [...shell[1].matchAll(/'([^']+)'/g)].map((entry) => entry[1]);
  assert.ok(paths.includes("./index.html"));
  assert.ok(paths.includes("./frontend/egid-mobile-polish.css"));
  assert.ok(paths.includes("./frontend/egid-map-polish.css"));
  assert.ok(paths.includes("./frontend/egid-map-polish.js"));
  assert.ok(paths.includes("./frontend/egid-customer-guide.js"));
  assert.ok(paths.includes("./frontend/egid-navigation-polish.js"));
});
