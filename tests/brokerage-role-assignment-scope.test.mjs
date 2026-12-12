import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const migration = await readFile(new URL("../supabase/migrations/20261212150000_brokerage_role_assignment_scope_v1.sql", import.meta.url), "utf8");
const inventory = await readFile(new URL("../docs/EGID_BROKERAGE_ROLE_SCOPE_AND_HUMAN_ASSIGNMENT_V1_2026-12-12.md", import.meta.url), "utf8");

test("brokerage role model extends only the observed role constraint with explicit staff roles", () => {
  for (const role of ["brokerage_supervisor", "brokerage_agent", "verification_officer", "project_manager"]) {
    assert.match(migration, new RegExp("'" + role + "'"));
  }
  assert.match(migration, /DROP CONSTRAINT IF EXISTS user_roles_role_check/);
  assert.match(migration, /ADD CONSTRAINT user_roles_role_check CHECK/);
});

test("case assignment requires an authenticated human, approved agent and direct supervisor", () => {
  assert.match(migration, /v_actor uuid := auth\.uid\(\)/);
  assert.match(migration, /ur\.user_id = p_broker_user_id[\s\S]{0,120}ur\.role = 'brokerage_agent'[\s\S]{0,80}pr\.account_status = 'active'/);
  assert.match(migration, /ur\.user_id = p_supervisor_user_id[\s\S]{0,100}ur\.role IN \('brokerage_supervisor', 'platform_owner', 'platform_admin'\)/);
  assert.match(migration, /p_supervisor_user_id <> v_actor/);
  assert.match(migration, /length\(btrim\(p_reason\)\) < 8/);
  assert.match(migration, /FOR UPDATE/);
  assert.match(migration, /Closed brokerage cases cannot be reassigned/);
});

test("role lookup cannot enumerate arbitrary users' role membership", () => {
  assert.match(migration, /private\.has_current_egid_role\(p_role text\)/);
  assert.match(migration, /ur\.user_id = auth\.uid\(\)/);
  assert.doesNotMatch(migration, /has_egid_role\(p_user_id uuid/);
  assert.match(migration, /private\.has_current_egid_role\('finance'\)/);
});

test("assignment history is append-only and read-scoped", () => {
  assert.match(migration, /CREATE TABLE IF NOT EXISTS public\.brokerage_case_assignment_events/);
  assert.match(migration, /BEFORE UPDATE OR DELETE ON public\.brokerage_case_assignment_events/);
  assert.match(migration, /GRANT SELECT ON TABLE public\.brokerage_case_assignment_events TO authenticated/);
  assert.match(migration, /REVOKE ALL ON TABLE public\.brokerage_case_assignment_events FROM anon, authenticated/);
  assert.match(migration, /private\.is_current_brokerage_supervisor\(p_case_id uuid\)/);
  assert.match(migration, /event_no bigint GENERATED ALWAYS AS IDENTITY UNIQUE/);
  assert.match(migration, /private\.is_current_brokerage_supervisor\(brokerage_case_assignment_events\.case_id\)/);
});

test("brokerage staff receive scoped read access only; no direct write policy is added", () => {
  for (const table of ["brokerage_cases", "brokerage_viewings", "brokerage_offers", "brokerage_deals"]) {
    assert.match(migration, new RegExp("CREATE POLICY " + table + "_assigned_staff_read"));
  }
  assert.doesNotMatch(migration, /CREATE POLICY [^\n]+\s+ON public\.brokerage_(cases|viewings|offers|deals)[\s\S]{0,100}FOR (INSERT|UPDATE|DELETE|ALL)/i);
  assert.match(migration, /Broker\/supervisor access is read-only in this phase/);
});

test("finance can read commissions without receiving a new write policy", () => {
  assert.match(migration, /CREATE POLICY brokerage_commissions_finance_read/);
  assert.match(migration, /private\.has_current_egid_role\('finance'\)/);
  assert.doesNotMatch(migration, /CREATE POLICY brokerage_commissions_finance_read[\s\S]{0,180}FOR (INSERT|UPDATE|DELETE|ALL)/i);
});

test("scope contract states the direct-manager and former-assignee boundaries", () => {
  assert.match(inventory, /direct human supervisor/i);
  assert.match(inventory, /former supervisor does not retain current case access/i);
  assert.match(inventory, /not applied to the live database/i);
  assert.match(inventory, /EGID1/i);
});
