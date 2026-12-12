import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const migration = await readFile(new URL("../supabase/migrations/20261212120000_brokerage_audit_event_history_v1.sql", import.meta.url), "utf8");
const guards = await readFile(new URL("../supabase/migrations/20261212123000_brokerage_status_and_amount_guards_v1.sql", import.meta.url), "utf8");
const app = await readFile(new URL("../App.tsx", import.meta.url), "utf8");

test("brokerage audit migration records before/after row snapshots for all core entities", () => {
  assert.match(migration, /CREATE TABLE IF NOT EXISTS public\.brokerage_audit_events/);
  for (const table of [
    "industrial_properties", "property_owners", "brokerage_cases",
    "brokerage_mandates", "brokerage_viewings", "brokerage_offers",
    "brokerage_deals", "brokerage_commissions",
  ]) {
    assert.match(migration, new RegExp("ON public\\." + table + "\\s+FOR EACH ROW EXECUTE FUNCTION private\\.write_brokerage_audit_event"));
  }
  assert.match(migration, /before_data jsonb/);
  assert.match(migration, /after_data jsonb/);
  assert.match(migration, /auth\.uid\(\)/);
});

test("brokerage audit evidence is read-only to authenticated administrators", () => {
  assert.match(migration, /ALTER TABLE public\.brokerage_audit_events ENABLE ROW LEVEL SECURITY/);
  assert.match(migration, /USING \(private\.is_platform_admin\(\)\)/);
  assert.match(migration, /REVOKE ALL ON TABLE public\.brokerage_audit_events FROM anon, authenticated/);
  assert.match(migration, /GRANT SELECT ON TABLE public\.brokerage_audit_events TO authenticated/);
  assert.match(migration, /REVOKE ALL ON FUNCTION private\.write_brokerage_audit_event\(\) FROM PUBLIC, anon, authenticated/);
  assert.doesNotMatch(migration, /GRANT (INSERT|UPDATE|DELETE|ALL).*brokerage_audit_events/i);
});

test("migration records request correlation and never claims live application", () => {
  assert.match(migration, /request_id text/);
  assert.match(migration, /current_setting\('request\.headers', true\)/);
  assert.match(migration, /append-only before\/after snapshots/);
});

test("brokerage financial amounts are positive in both database guards and UI validation", () => {
  assert.match(guards, /CHECK \(amount > 0\)/);
  assert.match(guards, /CHECK \(agreed_amount > 0\)/);
  assert.match(guards, /CHECK \(commission_amount > 0\)/);
  assert.match(app, /Number\.isFinite\(agreedAmount\)\|\|agreedAmount<=0/);
  assert.match(app, /Number\.isFinite\(amount\)\|\|amount<=0/);
});

test("brokerage status transitions are enforced in the database for each workflow table", () => {
  for (const table of [
    "brokerage_cases", "brokerage_mandates", "brokerage_viewings",
    "brokerage_offers", "brokerage_deals", "brokerage_commissions",
  ]) {
    assert.match(guards, new RegExp("ON public\\." + table + "\\s+FOR EACH ROW EXECUTE FUNCTION private\\.enforce_brokerage_status_transition"));
  }
  assert.match(guards, /Invalid % status transition/);
});

test("audit actor snapshots survive auth account deletion without mutating history", () => {
  assert.match(migration, /actor_user_id uuid, -- snapshot actor identity/);
  assert.doesNotMatch(migration, /actor_user_id uuid REFERENCES auth\.users/);
  assert.doesNotMatch(migration, /ON DELETE SET NULL/);
});

test("financial guard migration safely replaces both legacy and v1 checks", () => {
  for (const name of [
    "brokerage_offers_amount_check", "brokerage_offers_amount_positive_check",
    "brokerage_deals_agreed_amount_check", "brokerage_deals_agreed_amount_positive_check",
    "brokerage_commissions_commission_amount_check", "brokerage_commissions_amount_positive_check",
  ]) {
    assert.ok(guards.includes("DROP CONSTRAINT IF EXISTS " + name), "missing safe drop for " + name);
  }
});

test("brokerage audit event rows reject update and delete mutations", () => {
  assert.match(migration, /private\.prevent_brokerage_audit_mutation\(\)/);
  assert.match(migration, /BEFORE UPDATE OR DELETE ON public\.brokerage_audit_events/);
  assert.match(migration, /append-only; % is not permitted/);
});
