import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const migration = await readFile(new URL("../supabase/migrations/20261212140000_industrial_property_technical_legal_fields_v1.sql", import.meta.url), "utf8");
const app = await readFile(new URL("../App.tsx", import.meta.url), "utf8");

test("industrial property technical and legal fields are additive and nullable where evidence may be unknown", () => {
  for (const column of ["plot_number","block_number","plot_length_m","plot_width_m","building_height_m","clear_height_m","building_structure_type","electrical_capacity_kva","electrical_connection_status","water_status","drainage_status","natural_gas_status","telecom_status","fire_safety_status","fire_safety_notes","ownership_status","ownership_reference","building_permit_status","building_permit_reference"]) {
    assert.match(migration, new RegExp("ADD COLUMN IF NOT EXISTS " + column + "\\b"));
    assert.match(app, new RegExp("propertyDraft\\." + column + "|propertyDraft\\[" + column + "\\]"));
  }
});

test("unknown infrastructure and legal evidence are explicit and never default to compliant", () => {
  assert.match(migration, /DEFAULT 'unknown'/);
  assert.match(migration, /not a legal title certification/);
  assert.match(migration, /not an independent safety certification/);
  assert.match(app, /fire_safety_status:'unknown'/);
  assert.match(app, /ownership_status:'unknown'/);
  assert.match(app, /building_permit_status:'unknown'/);
});

test("technical numeric fields reject zero and negative values", () => {
  assert.match(migration, /plot_length_m > 0/);
  assert.match(migration, /plot_width_m > 0/);
  assert.match(migration, /electrical_capacity_kva > 0/);
  assert.match(app, /dimensionValues.*Number\.isFinite/);
});

test("internal evidence references are not part of public listing projections", () => {
  const queryStart = app.indexOf("supabase.from('industrial_properties')");
  assert.ok(queryStart >= 0, "public property query exists");
  const selectStart = app.indexOf(".select('", queryStart) + ".select('".length;
  const selectEnd = app.indexOf("')", selectStart);
  assert.ok(selectEnd > selectStart, "public property projection exists");
  const projection = app.slice(selectStart, selectEnd);
  assert.doesNotMatch(projection, /ownership_reference|building_permit_reference/);
});
