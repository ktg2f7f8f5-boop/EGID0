import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const plot = createRequire(import.meta.url)("../frappe_app/egid_core/public/portal/frontend/egid-plot.js");
const corners = (points) => points.map(({ x, y }) => [x, y]);
const sample = { code: "AST-1", name: "قطعة <b>1</b>", lang: "en", approved: true, area: 1200, perimeter: 140, crs: "EPSG:32636",
  points: [[379000, 3342000], [379040, 3342000], [379040, 3342030], [379000, 3342030]].map(([x, y]) => ({ x, y })),
  geo: [[30.2, 31.7], [30.2, 31.7004], [30.2003, 31.7004], [30.2003, 31.7]].map(([latitude, longitude]) => ({ latitude, longitude })) };

test("survey points are read from a table, a list and a drawing", () => {
  const expected = [[0, 0], [40, 0], [40, 30], [0, 30]];
  assert.deepEqual(corners(plot.readPoints("Point,X,Y\nP1,0,0\nP2,40,0\nP3,40,30\nP4,0,30").shapes[0]), expected);
  assert.deepEqual(corners(plot.readPoints("P1\t0\t0\nP2\t40\t0\nP3\t40\t30\nP4\t0\t30").shapes[0]), expected);
  assert.deepEqual(corners(plot.readPoints(JSON.stringify(expected.map(([x, y]) => ({ x, y })))).shapes[0]), expected);
  const drawing = plot.readPoints(plot.files.dxf(sample));
  assert.equal(drawing.units, "Meters");
  assert.deepEqual(corners(drawing.shapes[0]), corners(sample.points));
  assert.deepEqual(plot.readControls("CP1, 0, 0, 379000, 3342000"), [{ id: "CP1", source_x: 0, source_y: 0, target_x: 379000, target_y: 3342000 }]);
});

test("a modern drawing offers its closed boundaries from the largest, and refuses curves", () => {
  const line = (points, closed, extra = []) => [0, "LWPOLYLINE", 90, points.length, 70, closed, ...points.flatMap(([x, y]) => [10, x, 20, y]), ...extra];
  const file = (...shapes) => [0, "SECTION", 2, "HEADER", 9, "$INSUNITS", 70, 4, 0, "ENDSEC", 0, "SECTION", 2, "ENTITIES", ...shapes.flat(), 0, "ENDSEC", 0, "EOF"].join("\n");
  const small = [[0, 0], [2, 0], [2, 2]], big = [[0, 0], [9, 0], [9, 9], [0, 9]];
  const found = plot.readPoints(file(line(small, 1), line(big, 1), line(big.map(([x, y]) => [x * 5, y]), 0)));
  assert.equal(found.units, "Millimeters");
  assert.deepEqual(found.shapes.map((shape) => shape.length), [4, 3]);
  assert.throws(() => plot.readPoints(file(line(big, 1, [42, 0.5]))), /curved/);
});

test("degrees and open or empty input are never accepted as a drawing", () => {
  assert.throws(() => plot.readPoints(plot.files.geojson(sample)), /degrees/);
  for (const text of ["", "hello", "P1,0,0\nP2,1,1", "[]"]) assert.throws(() => plot.readPoints(text));
});

test("sides carry their real length and the direction they face, in either point order", () => {
  const faces = (points) => plot.sides(points).map((side) => [side.length, side.face[1]]);
  assert.deepEqual(faces(sample.points), [[40, "South"], [30, "East"], [40, "North"], [30, "West"]]);
  assert.deepEqual(faces([...sample.points].reverse()), [[40, "North"], [30, "East"], [40, "South"], [30, "West"]]);
});

test("exports keep the points, close the ring and say when a boundary is a draft", () => {
  const ring = JSON.parse(plot.files.geojson(sample)).features[0].geometry.coordinates[0];
  assert.deepEqual(ring[0], [31.7, 30.2]);
  assert.deepEqual(ring[0], ring[4]);
  assert.match(plot.files.kml(sample), /<coordinates>31\.7,30\.2,0 /);
  assert.doesNotMatch(plot.files.kml(sample), /<b>/);
  assert.match(plot.files.csv(sample), /P1,379000,3342000,30\.2,31\.7,P1-P2,40\.000/);
  assert.match(plot.files.kml({ ...sample, approved: false }), /Draft/);
  assert.equal(plot.fromAsset({ cad_transformed_vertices_json: "" }), null);
});

test("map links open the same place in every map app and refuse a missing place", () => {
  const html = plot.links(30.2045514, 31.7491324, "AST 18", "en");
  for (const part of ["google.com/maps/search/?api=1&amp;query=30.2045514,31.7491324", "maps.apple.com/?ll=30.2045514,31.7491324", "earth.google.com/web/search/30.2045514,31.7491324",
    "mapswithme://map?v=1&amp;ll=30.2045514,31.7491324&amp;n=AST%2018"]) assert.ok(html.includes(part), part);
  for (const place of [[null, 31], ["", ""], [0, 0], [95, 31]]) assert.equal(plot.links(...place, "x", "en"), "");
});

const recorded = { name: "EGID-AST-0001", asset_reference_code: "AST-1", title_ar: "قطعة <img src=x>", city: "Demo City", asset_type: "Industrial Land", plot_number: "18", industrial_activity: "EGID-CLS-00001", activity_ar: "الصناعات الغذائية", activity_en: "Food", land_area_sqm: 1200, neighbour_north: "شارع 20 م",
  electrical_capacity_kva: 0, water_status: "Unknown", cad_calibration_status: "Approved", cad_boundary_review_status: "Verified", cad_target_crs: "EPSG:32636", cad_source_units: "Meters", cad_measured_area_sqm: 1200, cad_perimeter_m: 140,
  cad_rms_error_m: 0, cad_control_points_count: 4, latitude: 30.2, longitude: 31.7, ownership_reference: "SECRET-DEED", internal_notes: "SECRET-NOTE", submitted_by: "SECRET-USER",
  cad_transformed_vertices_json: JSON.stringify(sample.points), cad_map_vertices_json: JSON.stringify(sample.geo), cad_source_vertices_json: JSON.stringify([[0, 0], [40, 0], [40, 30], [0, 30]].map(([x, y]) => ({ x, y }))),
  cad_control_points_json: JSON.stringify([{ id: "CP1", source_x: 0, source_y: 0, target_x: 379000, target_y: 3342000 }]), cad_control_residuals_json: "[0.0123]",
  data_sources: [{ datum: "Area", source: "Survey", checked_on: "2026-12-01" }] };

test("the printed sheet holds every recorded value, the control points and the satellite outline", () => {
  const page = plot.sheet(plot.fromAsset(recorded, { lang: "ar" }));
  for (const part of ["أرض صناعية", "الصناعات الغذائية", "1,200 m²", "شارع 20 م", "بحري", "RMS", "0 m", "CP1", "0.0123", "Survey", "P1 – P2", "World_Imagery", "30.2000000", "<polygon"]) assert.ok(page.includes(part), part);
  for (const part of ["SECRET", "EGID-CLS", "Unknown", "غير معروف", "<img src=x>", "kVA"]) assert.ok(!page.includes(part), part);
});

test("a drawing without calibration prints as a drawing, never as an approved boundary on the map", () => {
  const asset = { ...recorded, cad_transformed_vertices_json: "", cad_map_vertices_json: "", cad_calibration_status: "Not Started" };
  assert.equal(plot.fromAsset(asset, { lang: "en" }), null);
  const raw = plot.fromAsset(asset, { lang: "en", drawing: true });
  assert.deepEqual([raw.raw, raw.approved, raw.geo.length, raw.area], [true, false, 0, 1200]);
  const page = plot.sheet(raw);
  assert.match(page, /A reference point only, not the plot boundary/);
  assert.ok(!page.includes("RMS") && !page.includes("The plot on satellite imagery"));
  assert.ok(!plot.html(raw).includes("DXF") && !page.includes("Faces") && !page.includes("translate(412 30)"));
  assert.match(plot.files.csv({ ...raw, unit: "" }), /Point,X,Y,.*drawing units/);
  assert.equal(plot.fromAsset({ ...asset, cad_source_units: "Feet" }, { lang: "en", drawing: true }).area, null);
});
