import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const app = await readFile(new URL("../App.tsx", import.meta.url), "utf8");
const doc = await readFile(new URL("../docs/EGID_DATA_OWNERSHIP_AND_INTEGRATION_CONTRACT_2026-12-12.md", import.meta.url), "utf8");
const assetDocType = await readFile(new URL("../frappe_app/egid_core/egid_core/doctype/egid_industrial_asset/egid_industrial_asset.json", import.meta.url), "utf8");

test("React property workflows use the declared Supabase system of record", () => {
  assert.match(app, /supabase\.from\('industrial_properties'\)/);
  assert.doesNotMatch(app, /EGIDFrappeClient/);
  assert.match(doc, /Supabase `industrial_properties`/);
  assert.match(doc, /Isolated parallel prototype/);
});

test("Frappe industrial asset DocType is explicitly documented as a separate prototype", () => {
  assert.match(assetDocType, /EGID Industrial Asset/);
  assert.match(doc, /not a synchronized single record store/);
  assert.match(doc, /Never dual-write the same business entity/);
});

test("cross-system integration contract preserves identity and idempotency boundaries", () => {
  assert.match(doc, /idempotency key/);
  assert.match(doc, /human principal/);
  assert.match(doc, /Customer identity and staff identity are not inferred/);
  assert.match(doc, /No secrets, service-role keys or Runtime bearer tokens are shipped to the browser/);
});
