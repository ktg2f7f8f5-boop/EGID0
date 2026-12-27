import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import test from "node:test";

const register = JSON.parse(readFileSync("docs/requirements.json", "utf8"));
const PROVEN = ["TESTED", "VERIFIED", "ACCEPTED_BY_OWNER"];

test("every requirement is complete and its evidence exists", () => {
  const ids = register.requirements.map((row) => row.id);
  assert.equal(new Set(ids).size, ids.length);
  for (const row of register.requirements) {
    for (const field of ["description", "category", "status", "risk", "next_action", "acceptance_criteria"]) assert.ok(row[field], `${row.id} ${field}`);
    assert.ok(register.states.includes(row.status), `${row.id} ${row.status}`);
    for (const path of [...row.implementation_evidence, ...row.test_evidence]) assert.ok(existsSync(path), `${row.id} ${path}`);
    for (const id of row.dependencies) assert.ok(ids.includes(id), `${row.id} ${id}`);
    if (PROVEN.includes(row.status)) assert.ok(row.implementation_evidence.length && row.test_evidence.length, `${row.id} has no proof`);
  }
});
