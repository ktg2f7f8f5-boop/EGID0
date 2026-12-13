import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const html = await readFile(new URL("../index.html", import.meta.url), "utf8");
const css = await readFile(new URL("../frontend/egid-map-polish.css", import.meta.url), "utf8");
const js = await readFile(new URL("../frontend/egid-map-polish.js", import.meta.url), "utf8");

test("industrial maps load the responsive presentation layer without replacing Leaflet or Frappe", () => {
  assert.match(html, /frontend\/egid-map-polish\.css/);
  assert.match(html, /frontend\/egid-map-polish\.js/);
  assert.match(html, /window\.egidLoadLeaflet/);
  assert.match(html, /window\.EGID_GEO/);
  assert.match(css, /#egid-map/);
  assert.match(css, /safe-area|dvh|clamp\(/);
});

test("map interaction preserves coordinate provenance and avoids false plot-boundary claims", () => {
  assert.match(js, /reference points/);
  assert.match(js, /لا تمثل حدود القطعة/);
  assert.match(js, /invalidateSize/);
  assert.match(js, /ResizeObserver/);
  assert.match(js, /scrollWheelZoom\.disable/);
  assert.match(js, /aria-pressed/);
  assert.match(js, /control\.scale/);
  assert.match(js, /window\.EGID_GEO = \{\}/);
  assert.match(js, /listPublishedAssets/);
  assert.match(js, /no published assets with verified coordinates are available yet/);
  assert.match(js, /Base-map preview only/);
});

test("static preview keeps the base map when Frappe is not connected", () => {
  assert.match(js, /originalInit\(\)/);
  assert.match(js, /Base-map preview only/);
  assert.match(js, /map remains available/);
  assert.doesNotMatch(js, /map\.remove\(\); window\._egidMap = null/);
  assert.match(html, /map\.setView\(\[26\.8, 30\.8\], 5\)/);
});
