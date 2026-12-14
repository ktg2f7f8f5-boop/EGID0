import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const app = await readFile(new URL("../App.tsx", import.meta.url), "utf8");

test("brokerage request captures structured industrial requirements in the case record", () => {
  for (const field of [
    "industrial_activity:propertyActivity",
    "preferred_city:propertyPreferredCity",
    "area_min_sqm:areaMin",
    "area_max_sqm:areaMax",
    "electrical_capacity_need_kva:powerNeed",
    "license_requirement:propertyLicenseNeed",
    "target_timeline:propertyTargetTimeline",
  ]) assert.ok(app.includes(field), `missing structured requirement: ${field}`);
  assert.match(app, /requirements:\{[^}]*industrial_activity:[^}]*preferred_city:/s);
});

test("brokerage budget and area ranges reject invalid or inverted values", () => {
  assert.match(app, /min>max/);
  assert.match(app, /areaMin>areaMax/);
  assert.match(app, /!Number\.isFinite\(areaMin\)/);
  assert.match(app, /!Number\.isFinite\(powerNeed\)/);
});

test("brokerage request keeps explicit review boundary and does not accept client file uploads", () => {
  assert.match(app, /لا تُرسل صورًا أو مستندات/);
  assert.match(app, /لا تُعد عرضًا أو التزامًا تعاقديًا/);
  assert.match(app, /status:'new'/);
});

test("admin brokerage queue displays the structured intake for qualification", () => {
  assert.match(app, /item\.requirements\?\.industrial_activity/);
  assert.match(app, /item\.requirements\?\.preferred_city/);
  assert.match(app, /item\.requirements\?\.area_min_sqm/);
  assert.match(app, /item\.requirements\?\.budget_min/);
  assert.match(app, /item\.requirements\.electrical_capacity_need_kva/);
  assert.match(app, /item\.requirements\?\.license_requirement/);
  assert.match(app, /item\.requirements\?\.target_timeline/);
});
