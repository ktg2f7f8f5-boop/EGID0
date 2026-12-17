import test from "node:test";
import assert from "node:assert/strict";
import { readFile, access } from "node:fs/promises";
import path from "node:path";

const root = path.resolve(new URL("..", import.meta.url).pathname);
const modulesFile = path.join(root, "frappe_app/egid_core/modules.txt");
const appRoot = path.join(root, "frappe_app/egid_core");

test("Frappe module registry has unique names and matching import packages", async () => {
  const names = (await readFile(modulesFile, "utf8")).split(/\r?\n/).map(x => x.trim()).filter(Boolean);
  assert.equal(new Set(names).size, names.length, "module names must be unique");
  assert.deepEqual(names, [
    "EGID Core", "EGID CRM", "EGID Assets", "EGID Brokerage", "EGID Services",
    "EGID Projects", "EGID Finance", "EGID Compliance", "EGID Operations", "EGID Governance"
  ]);
  for (const name of names) {
    const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
    await access(path.join(appRoot, slug, "__init__.py"));
    await access(path.join(appRoot, slug, "doctype", "__init__.py"));
    await access(path.join(appRoot, slug, "README.md"));
  }
});

test("Frappe v16 is the active branch shell while external legacy preview ownership remains isolated", async () => {
  const adr = await readFile(path.join(root, "docs/ADR-002-FRAPPE-V16-PRIMARY-ARCHITECTURE.md"), "utf8");
  const readme = await readFile(path.join(root, "frappe_app/README.md"), "utf8");
  assert.match(adr, /Frappe Framework v16 is the primary EGID application shell/);
  assert.match(adr, /Frappe Web Portal is the default customer-facing interface/);
  assert.match(adr, /No dual-write/);
  assert.match(adr, /legacy preview domain that remains deployed outside this branch/);
  assert.match(adr, /Frappe DocTypes on MariaDB are the active implementation and target transaction model in this branch/);
  assert.ok(adr.includes("archive/react-supabase-original"));
  assert.match(readme, /module directories are architectural scaffolding/);
});
