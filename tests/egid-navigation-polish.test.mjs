import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";

const nav = fs.readFileSync("frontend/egid-navigation-polish.js", "utf8");
const html = fs.readFileSync("index.html", "utf8");
const worker = fs.readFileSync("sw.js", "utf8");

test("V29 navigation enhancements are loaded after the V16 shell and guide", () => {
  assert.ok(html.indexOf('<script src="frontend/egid-customer-guide.js">') < html.indexOf('<script src="frontend/egid-navigation-polish.js">'));
  assert.match(worker, /\.\/frontend\/egid-navigation-polish\.js/);
});

test("only one unified pointer swipe listener is installed", () => {
  assert.equal((nav.match(/addEventListener\("pointerdown"/g) || []).length, 1);
  assert.doesNotMatch(html, /Unified RTL\/LTR Swipe Navigation \(Single Listener/);
  assert.doesNotMatch(nav, /touchstart|touchmove/);
});

test("navigation preserves role guards and supports RTL/LTR back and forward history", () => {
  assert.match(nav, /window\.canSee\(viewName\)/);
  assert.match(nav, /const back = rtl \? dx < 0 : dx > 0/);
  assert.match(nav, /histGo\(hi - 1\)/);
  assert.match(nav, /histGo\(hi \+ 1\)/);
});

test("rerender removes stale page before mounting to avoid duplicate IDs", () => {
  assert.match(nav, /if \(!push && main && main\.lastElementChild\) main\.lastElementChild\.remove\(\)/);
});

test("navigation adds accessible breadcrumbs and avoids duplicate consecutive history entries", () => {
  assert.match(nav, /Breadcrumb navigation/);
  assert.match(nav, /egid-v29-nav-strip/);
  assert.match(nav, /current\.view === viewName/);
});

test("swipe gestures ignore controls, forms, maps and horizontal data tables", () => {
  assert.match(nav, /input,textarea,select,button,a/);
  assert.match(nav, /leaflet-container/);
  assert.match(nav, /tbl-wrap/);
});

test("navigation JavaScript parses without syntax errors", () => {
  assert.doesNotThrow(() => new vm.Script(nav));
});
