import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const guide = fs.readFileSync("frontend/egid-customer-guide.js", "utf8");
const html = fs.readFileSync("index.html", "utf8");
const worker = fs.readFileSync("sw.js", "utf8");
const frappeClient = fs.readFileSync("frontend/egid-frappe-client.js", "utf8");

test("customer guide is loaded after and preserves the internal assistant", () => {
  assert.ok(html.indexOf('frontend/egid-assistant-hub.js') < html.indexOf('frontend/egid-customer-guide.js'));
  assert.match(guide, /window\.EGIDInternalAssistant = internal/);
  assert.match(guide, /openInternal/);
  assert.match(guide, /window\.sendAiMessage = \(\.\.\.args\) => openInternal\(\.\.\.args\)/);
  assert.match(guide, /button\.onclick = openGuide/);
});

test("customer guide covers all project stages, optional extensions, services and workflows", () => {
  assert.match(guide, /const stages = \[/);
  assert.match(guide, /const optional = \[/);
  assert.match(guide, /const services = \[/);
  assert.match(guide, /const workflows = \[/);
  assert.equal((guide.match(/\["[^"]+","[^"]+","(?:opps|opp|services|projects|deal|consult|lic|fin|export|workspace)","/g) || []).length >= 35, true);
});

test("guidance provides search, contextual routes and direct navigation", () => {
  assert.match(guide, /function currentRoute\(\)/);
  assert.match(guide, /function renderResults\(query\)/);
  assert.match(guide, /window\.go\(target\)/);
  assert.match(guide, /egid-guide-query/);
  assert.match(guide, /Suggested paths|المسارات المقترحة/);
});

test("customer guidance is read-only and does not call backend or mutate records", () => {
  assert.match(guide, /does not submit requests or approve data/);
  assert.doesNotMatch(guide, /fetch\(|XMLHttpRequest|askAssistant\(|createDocument\(|submitAsset/);
});

test("service worker refreshes the shell and caches the customer guide", () => {
  assert.match(worker, /egid-v29-customer-guide-navigation-20261213/);
  assert.match(worker, /\.\/frontend\/egid-customer-guide\.js/);
});

test("customer guide JavaScript parses without syntax errors", () => {
  assert.doesNotThrow(() => new vm.Script(guide));
});

test("assistant hydrates full public EGID content and published services from Frappe", () => {
  assert.match(frappeClient, /getReferenceCatalog/);
  assert.match(frappeClient, /getPublishedServiceCatalog/);
  assert.match(guide, /client\.getReferenceCatalog\(\)/);
  assert.match(guide, /client\.getPublishedServiceCatalog/);
  assert.match(guide, /remoteCatalog\.project_stages/);
  assert.match(guide, /remoteCatalog\.service_categories/);
  assert.match(guide, /remoteCatalog\.guide_sections/);
  assert.match(guide, /remoteCatalog\.operating_workflows/);
  assert.match(guide, /Published available services:/);
});

test("customer guidance distinguishes draft reference content from published service availability", () => {
  assert.match(guide, /Draft - EGID Review Required|content_status/);
  assert.match(guide, /Published & approved/);
  assert.match(guide, /availability_status/);
  assert.match(guide, /Promise\.allSettled/);
});

test("customer search indexes each entry's keyword aliases as well as its title", () => {
  assert.match(guide, /itemSearch\(\[item\.ar,item\.en,item\.route,item\.keys\]\)/);
});

test("empty-search suggestions adapt to the active EGID section", () => {
  assert.match(guide, /suggestions\[currentRoute\(\)\.route\]/);
  assert.match(guide, /Compare industrial opportunities/);
  assert.match(guide, /Review project stages and completion gates/);
  assert.match(guide, /Explore financing options/);
});

test("assistant listens for backend configuration changes on window and retries the full catalog", () => {
  assert.match(guide, /window\.addEventListener\("egid:backend-config-changed"/);
  assert.match(guide, /remoteLoadStarted = false/);
  assert.match(guide, /client\.getReferenceCatalog\(\)/);
});

test("published stage document requirements are displayed from the Frappe API field", () => {
  assert.match(guide, /row\.documents \|\| row\.required_documents/);
  assert.match(guide, /Reference sections, stages and workflows loaded/);
});

test("customer assistant suggestions and search results respect the active role's route permissions", () => {
  assert.match(guide, /matches = matches\.filter\(item => typeof window\.canSee !== "function" \|\| window\.canSee\(item\.route\)\)/);
  assert.match(guide, /window\.go\(target\)/);
});

test("catalog and quick-navigation buttons disable forbidden routes and require explicit navigation confirmation", () => {
  assert.match(guide, /const permitted = typeof window\\.canSee !== "function" \\|\\| window\\.canSee\\(route \\|\\| "home"\\)/);
  assert.match(guide, /button\\.disabled = !permitted/);
  assert.match(guide, /if \\(permitted\\) showPath\\(label,route,detail \\|\\| ""\\)/);
  assert.match(guide, /window\\.canSee\\(route \\|\\| "home"\\)/);
  assert.match(guide, /open\\.addEventListener\\("click"/);
  assert.match(guide, /navigate\\(route\\)/);
});
