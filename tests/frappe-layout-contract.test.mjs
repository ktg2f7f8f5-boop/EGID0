import { execFileSync } from "node:child_process";
import test from "node:test";
import assert from "node:assert/strict";
import { access, readFile, readdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const frappeRoot = path.join(root, "frappe_app");
const appRoot = path.join(frappeRoot, "egid_core");

async function exists(file) {
  try { await access(file); return true; } catch { return false; }
}
async function walk(dir) {
  const out = [];
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...await walk(full));
    else out.push(full);
  }
  return out;
}
const slug = (value) => String(value || "").trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
const files = await walk(appRoot);
const relative = (file) => path.relative(root, file).split(path.sep).join("/");

test("Frappe distribution name, hooks app_name and Python package name are identical", async () => {
  const setup = await readFile(path.join(frappeRoot, "setup.py"), "utf8");
  const hooks = await readFile(path.join(appRoot, "hooks.py"), "utf8");
  const init = await readFile(path.join(appRoot, "__init__.py"), "utf8");
  const setupName = setup.match(/name\s*=\s*["']([^"']+)["']/)?.[1];
  const appName = hooks.match(/^app_name\s*=\s*["']([^"']+)["']/m)?.[1];
  const version = init.match(/__version__\s*=\s*["']([^"']+)["']/)?.[1];
  assert.equal(setupName, "egid_core");
  assert.equal(appName, setupName);
  assert.equal(path.basename(appRoot), appName);
  assert.ok(version, "Frappe Python package version is declared");
});

test("every modules.txt entry maps to a real importable module package", async () => {
  const modules = (await readFile(path.join(appRoot, "modules.txt"), "utf8")).split(/\r?\n/).map(x => x.trim()).filter(Boolean);
  assert.ok(modules.length >= 10);
  for (const moduleName of modules) {
    const moduleDir = path.join(appRoot, slug(moduleName));
    assert.ok(await exists(path.join(moduleDir, "__init__.py")), "missing module package for " + moduleName + ": " + relative(moduleDir));
  }
});

test("every DocType JSON, controller and Python package path agree", async () => {
  const definitions = files.filter(file => file.includes(path.sep + "doctype" + path.sep) && file.endsWith(".json"));
  assert.ok(definitions.length >= 25, "expected at least 25 DocType definitions, found " + definitions.length);
  for (const jsonPath of definitions) {
    const meta = JSON.parse(await readFile(jsonPath, "utf8"));
    const doctypeDir = path.dirname(jsonPath);
    const folder = path.basename(doctypeDir);
    const moduleDir = path.dirname(path.dirname(doctypeDir));
    assert.equal(meta.doctype, "DocType", relative(jsonPath));
    assert.equal(path.basename(jsonPath, ".json"), folder, relative(jsonPath));
    assert.equal(folder, slug(meta.name), "DocType name/path mismatch: " + relative(jsonPath) + " (" + meta.name + ")");
    assert.equal(path.basename(moduleDir), slug(meta.module), "DocType module/path mismatch: " + relative(jsonPath) + " (" + meta.module + ")");
    assert.ok(await exists(path.join(doctypeDir, "__init__.py")), "missing __init__.py: " + relative(doctypeDir));
    assert.ok(await exists(path.join(doctypeDir, folder + ".py")), "missing controller: " + relative(doctypeDir));
  }
});

test("every standard Frappe Page lives inside the module named by its metadata", async () => {
  const pages = [];
  for (const jsonPath of files.filter(file => file.includes(path.sep + "page" + path.sep) && file.endsWith(".json"))) {
    const meta = JSON.parse(await readFile(jsonPath, "utf8"));
    if (meta.doctype === "Page") pages.push({ jsonPath, meta });
  }
  assert.ok(pages.length >= 3);
  for (const { jsonPath, meta } of pages) {
    const pageDir = path.dirname(jsonPath);
    const folder = path.basename(pageDir);
    const moduleDir = path.dirname(path.dirname(pageDir));
    assert.equal(path.basename(jsonPath, ".json"), folder);
    assert.equal(folder, slug(meta.page_name || meta.name), "Page name/path mismatch: " + relative(jsonPath));
    assert.equal(path.basename(moduleDir), slug(meta.module), "Page module/path mismatch: " + relative(jsonPath) + " (" + meta.module + ")");
    assert.ok(await exists(path.join(pageDir, "__init__.py")), "missing page package: " + relative(pageDir));
    assert.ok(await exists(path.join(pageDir, folder + ".js")), "missing page script: " + relative(pageDir));
  }
});

test("hyphenated Frappe web routes resolve to underscore Python controllers", async () => {
  const www = path.join(appRoot, "www");
  for (const file of files.filter(file => file.startsWith(www + path.sep) && file.endsWith(".html"))) {
    const stem = path.basename(file, ".html").replace(/-/g, "_");
    assert.ok(await exists(path.join(www, stem + ".py")), "missing Frappe route controller for " + relative(file));
  }
});

test("all Frappe hook asset references resolve inside the app public directory", async () => {
  const hooks = await readFile(path.join(appRoot, "hooks.py"), "utf8");
  for (const match of hooks.matchAll(/\/assets\/egid_core\/(js|css)\/([^"'\s]+)|public\/(js|css)\/([^"'\s]+)/g)) {
    const kind = match[1] || match[3];
    const name = match[2] || match[4];
    assert.ok(await exists(path.join(appRoot, "public", kind, name)), "missing hook asset public/" + kind + "/" + name);
  }
});

test("Frappe runtime and browser workflows install CRM before EGID Core and use the same app-root copy", async () => {
  const runtime = await readFile(path.join(root, ".github/workflows/frappe-v16-runtime-checks.yml"), "utf8");
  const browser = await readFile(path.join(root, ".github/workflows/frappe-v16-browser-e2e.yml"), "utf8");
  const copilot = await readFile(path.join(root, ".github/workflows/copilot-setup-steps.yml"), "utf8");
  assert.ok(copilot.includes("jobs:\n  copilot-setup-steps:"));
  assert.ok(copilot.includes("runs-on: ubuntu-24.04"));
  const hooks = await readFile(path.join(appRoot, "hooks.py"), "utf8");
  assert.match(hooks, /required_apps\s*=\s*\["erpnext",\s*"crm"\]/);
  for (const [name, workflow, site] of [
    ["runtime", runtime, "egid.local"],
    ["browser", browser, "egid.local"],
    ["copilot", copilot, "trial.local"],
  ]) {
    const crmInstall = workflow.indexOf("bench --site " + site + " install-app crm");
    const egidInstall = workflow.indexOf("bench --site " + site + " install-app egid_core");
    assert.ok(crmInstall >= 0 && egidInstall > crmInstall, name + " workflow must install CRM before EGID Core");
    assert.ok(workflow.includes('printf "\\negid_core\\n" >> sites/apps.txt'));
  }
  assert.ok(runtime.includes("docker cp frappe_app/. egid-backend:"));
  assert.ok(browser.includes("docker cp frappe_app/. egid-backend:"));
  for (const workflow of [runtime, browser, copilot]) {
    assert.match(workflow, /v16\.63\.0/);
    // Pin CRM to its immutable release tag: the version-16 branch moves and breaks the SHA check.
    assert.match(workflow, /bench get-app .*--branch v16\.9\.0/);
    assert.doesNotMatch(workflow, /bench get-app .*--branch version-16/);
    assert.ok(workflow.includes('test "$(git -C apps/crm rev-parse HEAD)" = "77a694a4e0c6820781923654da9b48237ec53b96"'));
    assert.doesNotMatch(workflow, /--branch\s+77a694a4e0c6820781923654da9b48237ec53b96/);
  }
});

test("the active Frappe tree has no standalone React, Vite or Supabase application artifacts", async () => {
  assert.equal(await exists(path.join(root, "frontend")), false, "root frontend directory must not exist");
  for (const forbidden of ["package.json", "App.tsx", "main.tsx", "vite.config.ts", "supabase.ts", "001_initial_schema.sql", "supabase", "legacy/react-supabase"]) {
    assert.equal(await exists(path.join(root, forbidden)), false, "legacy path remains: " + forbidden);
  }
  const tracked = await walk(root);
  const forbiddenFiles = tracked.filter(file => /\.(tsx|jsx|sql|zip)$/i.test(file));
  assert.deepEqual(forbiddenFiles.map(relative), [], "legacy React/Supabase file extensions remain in active branch");
});

test("Python, workflow and Frappe asset filenames follow stable conventions without case collisions", async () => {
  const tracked = await walk(root);
  const folded = tracked.map(relative).map(x => x.toLowerCase());
  assert.equal(new Set(folded).size, folded.length, "case-insensitive path collision detected");
  for (const file of tracked.filter(x => x.endsWith(".py"))) {
    const name = path.basename(file);
    assert.match(name, /^(?:__init__|setup|[a-z0-9_]+)\.py$/, "Python module must use snake_case: " + relative(file));
  }
  for (const file of tracked.filter(x => x.startsWith(path.join(root, ".github", "workflows") + path.sep) && x.endsWith(".yml"))) {
    assert.match(path.basename(file), /^[a-z0-9]+(?:-[a-z0-9]+)*\.yml$/, "workflow name must use kebab-case: " + relative(file));
  }
  for (const file of tracked.filter(x => /\.(js|css)$/.test(x))) {
    const name = path.basename(file);
    if (file.includes(path.sep + "page" + path.sep)) {
      assert.match(name, /^[a-z0-9_]+\.(js|css)$/, "Frappe Page assets use the page snake_case stem: " + relative(file));
    } else if (file.includes(path.sep + "public" + path.sep)) {
      assert.match(name, /^[a-z0-9]+(?:-[a-z0-9]+)*\.(js|css)$/, "public assets use kebab-case: " + relative(file));
    }
  }
});


test("Frappe CI Redis endpoints match each workflow's service topology", async () => {
  const runtime = await readFile(path.join(root, ".github", "workflows", "frappe-v16-runtime-checks.yml"), "utf8");
  const browser = await readFile(path.join(root, ".github", "workflows", "frappe-v16-browser-e2e.yml"), "utf8");
  const copilot = await readFile(path.join(root, ".github", "workflows", "copilot-setup-steps.yml"), "utf8");

  for (const workflow of [runtime, browser]) {
    assert.ok(workflow.includes("bench set-config -g redis_cache redis://egid-redis-cache:6379"));
    assert.ok(workflow.includes("bench set-config -g redis_queue redis://egid-redis-queue:6379"));
    assert.ok(workflow.includes("bench set-config -g redis_socketio redis://egid-redis-queue:6379"));
  }

  for (const key of ["redis_cache", "redis_queue", "redis_socketio"]) {
    assert.ok(copilot.includes("bench set-config -g " + key + " redis://127.0.0.1:6379"));
  }
});


test("Cairo font assets are packaged under Frappe public assets; legacy root preview assets are absent", async () => {
  const fontNames = [
    "cairo-arabic-400-normal.woff2",
    "cairo-arabic-700-normal.woff2",
    "cairo-latin-400-normal.woff2",
    "cairo-latin-700-normal.woff2",
    "cairo-latin-ext-400-normal.woff2",
    "cairo-latin-ext-700-normal.woff2",
    "OFL-Cairo.txt",
  ];
  const fontDir = path.join(appRoot, "public", "fonts");
  const css = await readFile(path.join(appRoot, "public", "css", "egid-portal-rc7-catalog.css"), "utf8");
  const manifest = await readFile(path.join(frappeRoot, "MANIFEST.in"), "utf8");
  for (const name of fontNames) {
    assert.ok(await exists(path.join(fontDir, name)), "missing packaged Cairo asset: " + name);
    if (name.endsWith(".woff2")) {
      assert.ok(css.includes("/assets/egid_core/fonts/" + name), "Cairo font not referenced by Frappe asset URL: " + name);
    }
  }
  assert.ok(css.includes("#egid-portal"));
  assert.ok(css.includes("Cairo"));
  assert.ok(manifest.includes("woff2"));
  assert.equal(await exists(path.join(root, "fonts")), false, "legacy root fonts directory must be removed");
  assert.equal(await exists(path.join(root, "content")), false, "legacy root content directory must be removed");
  assert.equal(await exists(path.join(root, "robots.txt")), false, "legacy standalone preview robots.txt must be removed");
});

test("The static preview uses the real interface, says what it is, and its stage list matches the server's", async () => {
  execFileSync("python3", ["-B", path.join(root, "docs/preview/build.py"), "--check"]);
  const page = await readFile(path.join(root, "docs/preview/index.html"), "utf8");
  const script = await readFile(path.join(root, "docs/preview/preview.js"), "utf8");
  assert.match(page, /noindex/);
  assert.match(script, /www\/index\.html/);
  assert.match(script, /no server, accounts or saving/);
  // Every value that the server fills in has to be known to the preview, or be only a search-engine tag.
  const interfacePage = await readFile(path.join(frappeRoot, "egid_core/www/index.html"), "utf8");
  const names = [...interfacePage.matchAll(/\{\{\s*([\s\S]*?)\s*\}\}/g)].map((found) => found[1]).filter((name) => !/^seo\.|^_\(/.test(name));
  for (const name of new Set(names)) assert.ok(script.includes(`"${name}"`), "the preview does not fill " + name);
});

test("every workflow and the server's own file run MariaDB with the same snapshot setting", async () => {
  assert.match(await readFile(path.join(root, "deploy/mariadb/90-egid.cnf"), "utf8"), /^innodb_snapshot_isolation = OFF$/m);
  const folder = path.join(root, ".github/workflows");
  for (const name of await readdir(folder)) {
    const text = await readFile(path.join(folder, name), "utf8");
    if (/mariadb:11/.test(text)) assert.match(text, /innodb[-_]snapshot[-_]isolation=OFF/, name);
  }
});
