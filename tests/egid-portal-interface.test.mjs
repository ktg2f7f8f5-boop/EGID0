import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import vm from "node:vm";
import { access, readFile, readdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const app = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../frappe_app/egid_core");
const read = (file) => readFile(path.join(app, file), "utf8");
const frontend = "public/portal/frontend";
const [html, worker, hooks, client, journey] = await Promise.all([
  read("www/index.html"), read("www/sw.js"), read("hooks.py"),
  read(`${frontend}/egid-frappe-client.js`), read(`${frontend}/egid-live-journey.js`),
]);
const manifest = JSON.parse(await read("www/manifest.webmanifest"));
const shell = [...worker.match(/const SHELL = \[([\s\S]*?)\];/)[1].matchAll(/'([^']+)'/g)].map((match) => match[1]);
const localFile = (url) => url === "/" ? "www/index.html"
  : url === "/manifest.webmanifest" ? "www/manifest.webmanifest"
    : url.replace("/assets/egid_core/", "public/");

test("Frappe serves the EGID interface and its manifest", () => {
  assert.match(hooks, /^home_page = "index"$/m);
  assert.match(hooks, /page_renderer = \["egid_core\.manifest_renderer\.ManifestRenderer", "egid_core\.seo\.SitemapRenderer", "egid_core\.bot_shield\.RobotsRenderer"\]/);
  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.start_url, "/");
  assert.equal(manifest.scope, "/");
});

test("every packaged asset used by the interface exists", async () => {
  const css = (await readdir(path.join(app, frontend))).filter((name) => name.endsWith(".css"));
  const urls = new Set([...shell, ...manifest.icons.map((icon) => icon.src),
    ...[...html.matchAll(/["'](\/assets\/egid_core\/[^"'?]+)["']/g)].map((match) => match[1])]);
  for (const url of urls) await access(path.join(app, localFile(url)));
  for (const name of css) {
    for (const [, target] of (await read(`${frontend}/${name}`)).matchAll(/url\(['"]?(\.\.\/[^'")]+)/g)) {
      await access(path.join(app, frontend, target));
    }
  }
});

test("the cache version changes whenever a cached file changes", async () => {
  const hash = createHash("sha256");
  for (const url of shell) hash.update(await readFile(path.join(app, localFile(url))));
  const expected = "egid-" + hash.digest("hex").slice(0, 12);
  assert.ok(worker.includes(`const CACHE_VERSION = '${expected}'`),
    `Set CACHE_VERSION in www/sw.js to '${expected}', or browsers keep the old files`);
});

test("the service worker never handles private or authenticated routes", () => {
  for (const prefix of ["/api/", "/desk", "/app", "/login", "/logout", "/printview", "/socket.io", "/private/", "/egid-portal", "/egid-register"]) {
    assert.ok(worker.includes(`'${prefix}'`), `service worker must bypass ${prefix}`);
  }
});

test("the interface uses the live server and the real session token", () => {
  assert.match(html, /window\.EGID_API_BASE = window\.EGID_API_BASE \|\| window\.location\.origin;/);
  assert.ok(html.indexOf("egid-live-journey.js") > html.indexOf("egid-frappe-workflows.js"));
  assert.match(client, /X-Frappe-CSRF-Token/);
  assert.match(client, /context\.csrf_token/);
  assert.doesNotMatch(client, /document\.cookie/);
});

test("the live journey keeps no records in the browser and accepts no uploads", () => {
  assert.doesNotMatch(journey, /localStorage|sessionStorage|indexedDB|type="file"/);
  assert.match(journey, /contact_data_consent: 1/);
  assert.match(journey, /getElementById\("egid-rq-consent"\)\.checked/);
  assert.doesNotMatch(html, /type=["']file["']/);
});

test("no executable code is loaded from another site", async () => {
  const portal = await read("www/egid-portal.html");
  for (const page of [html, portal]) assert.doesNotMatch(page, /unpkg\.com|cdnjs|jsdelivr|generativelanguage\.googleapis/);
  const scripts = html.match(/script-src ([^;]+);/)[1];
  assert.doesNotMatch(scripts, /https?:/);
});

test("the page source ships no sample assets or site coordinates", () => {
  assert.match(html, /const DATA = \{\s*assets: \[\],/);
  assert.doesNotMatch(html, /EGID_GEO|\blat(itude)?: ?[23]\d\.\d/);
});

test("stages come from the server and the commission rate stays internal", async () => {
  assert.match(html, /id="egid-project-stages" type="application\/json">\{\{ project_stages \| tojson \}\}</);
  const pages = [html, await read("public/portal/frontend/egid-assistant-hub.js"), await read("api/v1/assistant_knowledge.py")];
  for (const page of pages) assert.doesNotMatch(page, /15% (consultation|and is)|عمولة (ال)?استشارة 15%|15% عمولة/);
});

test("the page stays light: images are separate files", () => {
  assert.doesNotMatch(html, /;base64,/);
  assert.ok(Buffer.byteLength(html) < 450_000, "the page must stay under 450 KB before compression");
});

test("the company store shows only server products and never offers payment", async () => {
  const shell = await readFile(new URL("../frappe_app/egid_core/www/index.html", import.meta.url), "utf8");
  const journey = await readFile(new URL("../frappe_app/egid_core/public/portal/frontend/egid-live-journey.js", import.meta.url), "utf8");
  const product = JSON.parse(await readFile(new URL("../frappe_app/egid_core/egid_services/doctype/egid_store_product/egid_store_product.json", import.meta.url), "utf8"));
  const options = product.fields.find((field) => field.fieldname === "category").options.split("\n");
  const screen = shell.slice(shell.indexOf("if (name === 'store')"), shell.indexOf("if (name === 'more') return"));
  for (const category of options) assert.ok(screen.includes(`en:'${category}'`), `store screen lacks ${category}`);
  assert.match(journey, /listStoreProducts/);
  assert.match(journey, /request_type: "Product Quotation"/);
  assert.ok(!product.fields.some((field) => field.fieldtype === "Currency" || /price|payment/.test(field.fieldname)));
});

test("site editing never offers customer or staff records", async () => {
  const [editor, workflows, page] = await Promise.all([
    read(`${frontend}/egid-site-content.js`), read(`${frontend}/egid-frappe-workflows.js`), read("www/egid-portal.html"),
  ]);
  const guarded = editor.match(/const PRIVATE = "([^"]+)"/)[1].split(",");
  for (const selector of ["#egid-live-journey", "#egid-project-list", "#egid-request-list", ".egid-portal__hero"]) {
    assert.ok(guarded.includes(selector), selector);
  }
  assert.match(page, /id="egid-project-list"/);
  assert.match(page, /id="egid-request-list"/);
  assert.match(workflows, /target\.dataset\.egidFixed = ""/);
  assert.doesNotMatch(editor, /innerHTML = (?!view\()/);
});

test("the site shows every published asset, not only the first fifty", async () => {
  const stored = Array.from({ length: 120 }, (_row, index) => ({ name: `A-${index}` }));
  const asked = [];
  const window = { location: { origin: "https://egid.test" } };
  vm.runInNewContext(client, { window, URL, AbortController, setTimeout, clearTimeout, document: { documentElement: { lang: "ar" } }, localStorage: { getItem: () => null },
    fetch: async (address) => {
      const query = new URL(address).searchParams, start = Number(query.get("start"));
      asked.push(start);
      return { ok: true, json: async () => ({ message: { items: stored.slice(start, start + Number(query.get("page_length"))) } }) };
    } });
  const { items } = await window.EGIDFrappeClient.create({ basePath: "https://egid.test" }).listPublishedAssets();
  assert.equal(items.length, 120);
  assert.deepEqual(asked, [0, 50, 100]);
});
