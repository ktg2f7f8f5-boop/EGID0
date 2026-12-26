import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const asset = JSON.parse(await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_industrial_asset/egid_industrial_asset.json", import.meta.url), "utf8"));
const controller = await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_industrial_asset/egid_industrial_asset.py", import.meta.url), "utf8");
const fields = new Map(asset.fields.map((field) => [field.fieldname, field]));

test("Frappe industrial asset DocType carries plot, building and infrastructure evidence fields", () => {
  for (const name of ["plot_number","block_number","plot_length_m","plot_width_m","building_height_m","clear_height_m","building_structure_type","electrical_capacity_kva","electrical_connection_status","water_status","drainage_status","natural_gas_status","telecom_status"]) {
    assert.ok(fields.has(name), "missing Frappe asset field: " + name);
  }
});

test("fire safety, ownership and building permit evidence defaults to unknown", () => {
  for (const name of ["fire_safety_status","ownership_status","building_permit_status"]) {
    assert.equal(fields.get(name)?.default, "Unknown", name + " must not default to compliant");
  }
  for (const name of ["fire_safety_notes","ownership_reference","building_permit_reference"]) {
    assert.equal(fields.get(name)?.permlevel, 1, name + " must remain internal evidence");
  }
});

test("technical dimensions and capacity are numeric fields", () => {
  for (const name of ["plot_length_m","plot_width_m","building_height_m","clear_height_m","electrical_capacity_kva"]) {
    assert.equal(fields.get(name)?.fieldtype, "Float", name);
  }
});

test("optional technical Float defaults do not block Frappe asset creation", () => {
  assert.match(controller, /value in \(None, "", 0, 0\.0\)/);
  assert.match(controller, /not math\.isfinite\(numeric_value\) or numeric_value < 0/);
});
