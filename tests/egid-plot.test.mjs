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
