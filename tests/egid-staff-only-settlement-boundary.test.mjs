import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const migration = await readFile(new URL("../supabase/migrations/20261214120000_egid_staff_only_settlement_records.sql", import.meta.url), "utf8");

test("legacy Supabase payment table no longer accepts client inserts and preserves history", () => {
  assert.match(migration, /DROP POLICY IF EXISTS payments_client_submit/i);
  assert.match(migration, /REVOKE INSERT ON TABLE public\.payments FROM anon, authenticated/i);
  assert.doesNotMatch(migration, /\bDELETE\s+FROM\s+public\.payments/i);
  assert.doesNotMatch(migration, /DROP TABLE\s+public\.payments/i);
});
