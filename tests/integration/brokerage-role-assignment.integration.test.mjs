import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { PGlite } from "@electric-sql/pglite";

const migration = await readFile(
  new URL("../../supabase/migrations/20261212150000_brokerage_role_assignment_scope_v1.sql", import.meta.url),
  "utf8",
);
const ids = {
  owner:"00000000-0000-4000-8000-000000000001",
  brokerA:"00000000-0000-4000-8000-000000000002",
  brokerB:"00000000-0000-4000-8000-000000000003",
  supervisorA:"00000000-0000-4000-8000-000000000004",
  supervisorB:"00000000-0000-4000-8000-000000000005",
  client:"00000000-0000-4000-8000-000000000006",
  finance:"00000000-0000-4000-8000-000000000007",
  ordinary:"00000000-0000-4000-8000-000000000008",
  pendingBroker:"00000000-0000-4000-8000-000000000009",
};
const cases = {
  one:"10000000-0000-4000-8000-000000000001",
  two:"10000000-0000-4000-8000-000000000002",
  closed:"10000000-0000-4000-8000-000000000003",
  four:"10000000-0000-4000-8000-000000000004",
};
const dealId = "20000000-0000-4000-8000-000000000001";
const dealTwoId = "20000000-0000-4000-8000-000000000002";
const dealFourId = "20000000-0000-4000-8000-000000000004";

async function createHarness() {
  const db = new PGlite();
  const schema = [
    "CREATE ROLE anon NOLOGIN;",
    "CREATE ROLE authenticated NOLOGIN;",
    "CREATE SCHEMA auth;",
    "CREATE SCHEMA private;",
    "CREATE TABLE auth.users (id uuid PRIMARY KEY);",
    "CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;",
    "GRANT USAGE ON SCHEMA auth TO anon, authenticated;",
    "GRANT EXECUTE ON FUNCTION auth.uid() TO anon, authenticated;",
    "CREATE TABLE public.profiles (id uuid PRIMARY KEY REFERENCES auth.users(id), display_name text NOT NULL DEFAULT '', account_status text NOT NULL DEFAULT 'pending' CHECK (account_status IN ('pending','active','suspended','closed')));",
    "CREATE TABLE public.user_roles (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), user_id uuid NOT NULL REFERENCES auth.users(id), role text NOT NULL, granted_by uuid REFERENCES auth.users(id), CONSTRAINT user_roles_role_check CHECK (role = ANY (ARRAY['platform_owner','platform_admin','operations','finance','expert','client']::text[])));",
    "CREATE TABLE public.platform_ownership (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), user_id uuid NOT NULL UNIQUE REFERENCES auth.users(id));",
    "CREATE TABLE public.brokerage_cases (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), client_user_id uuid NOT NULL REFERENCES auth.users(id), assigned_to uuid REFERENCES auth.users(id), request_type text NOT NULL DEFAULT 'purchase', requirements jsonb NOT NULL DEFAULT '{}'::jsonb, status text NOT NULL DEFAULT 'new', created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now());",
    "CREATE TABLE public.brokerage_viewings (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), case_id uuid NOT NULL REFERENCES public.brokerage_cases(id), scheduled_at timestamptz NOT NULL DEFAULT now(), location_notes text, status text NOT NULL DEFAULT 'scheduled', created_by uuid REFERENCES auth.users(id));",
    "CREATE TABLE public.brokerage_offers (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), case_id uuid NOT NULL REFERENCES public.brokerage_cases(id), submitted_by uuid REFERENCES auth.users(id), amount numeric NOT NULL, currency char(3) NOT NULL DEFAULT 'EGP', terms_ar text, terms_en text, status text NOT NULL DEFAULT 'submitted');",
    "CREATE TABLE public.brokerage_deals (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), case_id uuid NOT NULL UNIQUE REFERENCES public.brokerage_cases(id), agreed_amount numeric NOT NULL, currency char(3) NOT NULL DEFAULT 'EGP', closed_at timestamptz, agreement_reference text, status text NOT NULL DEFAULT 'pending');",
    "CREATE TABLE public.brokerage_commissions (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), deal_id uuid NOT NULL REFERENCES public.brokerage_deals(id), payer_user_id uuid REFERENCES auth.users(id), commission_amount numeric NOT NULL, currency char(3) NOT NULL DEFAULT 'EGP', due_date date, status text NOT NULL DEFAULT 'pending');",
    "CREATE FUNCTION private.is_platform_admin() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, auth, pg_temp AS $$ SELECT EXISTS (SELECT 1 FROM public.platform_ownership po WHERE po.user_id = auth.uid()) OR EXISTS (SELECT 1 FROM public.user_roles ur WHERE ur.user_id = auth.uid() AND ur.role IN ('platform_owner','platform_admin')) $$;",
    "GRANT USAGE ON SCHEMA public, private TO anon, authenticated;",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON public.brokerage_cases, public.brokerage_viewings, public.brokerage_offers, public.brokerage_deals, public.brokerage_commissions, public.user_roles, public.platform_ownership, public.profiles TO authenticated;",
    "ALTER TABLE public.brokerage_cases ENABLE ROW LEVEL SECURITY;",
    "ALTER TABLE public.brokerage_viewings ENABLE ROW LEVEL SECURITY;",
    "ALTER TABLE public.brokerage_offers ENABLE ROW LEVEL SECURITY;",
    "ALTER TABLE public.brokerage_deals ENABLE ROW LEVEL SECURITY;",
    "ALTER TABLE public.brokerage_commissions ENABLE ROW LEVEL SECURITY;"
  ].join("\n");
  await db.exec(schema);


  await db.exec(migration);
  await db.exec("GRANT SELECT ON public.brokerage_case_assignment_events TO authenticated; GRANT SELECT, INSERT, UPDATE, DELETE ON public.brokerage_cases, public.brokerage_viewings, public.brokerage_offers, public.brokerage_deals, public.brokerage_commissions TO authenticated;");
  const seed = [
    "INSERT INTO auth.users (id) VALUES " +
      [ids.owner,ids.brokerA,ids.brokerB,ids.supervisorA,ids.supervisorB,ids.client,ids.finance,ids.ordinary,ids.pendingBroker]
        .map(id => "('" + id + "')").join(",") + ";",
    "INSERT INTO public.profiles (id, account_status) SELECT id, CASE WHEN id='" + ids.pendingBroker + "' THEN 'pending' ELSE 'active' END FROM auth.users;",
    "INSERT INTO public.user_roles (user_id, role) VALUES " + [
      [ids.owner,"platform_owner"],[ids.brokerA,"brokerage_agent"],[ids.brokerB,"brokerage_agent"],
      [ids.supervisorA,"brokerage_supervisor"],[ids.supervisorB,"brokerage_supervisor"],
      [ids.finance,"finance"],[ids.pendingBroker,"brokerage_agent"]
    ].map(([id,role]) => "('" + id + "','" + role + "')").join(",") + ";",
    "INSERT INTO public.platform_ownership (user_id) VALUES ('" + ids.owner + "');",
    "INSERT INTO public.brokerage_cases (id, client_user_id, status) VALUES " +
      [[cases.one,"new"],[cases.two,"new"],[cases.closed,"won"],[cases.four,"new"]]
        .map(([id,status]) => "('" + id + "','" + ids.client + "','" + status + "')").join(",") + ";"
  ].join("\n");
  await db.exec(seed);
  return db;
}

async function asUser(db, userId, callback, role = "authenticated") {
  await db.query("SET ROLE " + role);
  await db.query("SELECT set_config('request.jwt.claim.sub', $1, false)", [userId]);
  try {
    return await callback();
  } finally {
    await db.query("RESET ROLE");
    await db.query("SELECT set_config('request.jwt.claim.sub', '', false)");
  }
}

async function assign(db, actor, caseId, broker, supervisor, reason, expected = null) {
  return asUser(db, actor, () => db.query(
    "SELECT * FROM public.assign_brokerage_case($1,$2,$3,$4,$5)",
    [caseId, broker, supervisor, reason, expected],
  ));
}

test("brokerage assignment migration passes PostgreSQL integration and RLS scenarios", async () => {
  const db = await createHarness();
  try {
    const first = await assign(db, ids.owner, cases.one, ids.brokerA, ids.supervisorA, "Initial verified assignment");
    assert.equal(first.rows.length, 1);
    assert.equal(first.rows[0].broker_user_id, ids.brokerA);
    assert.equal(first.rows[0].supervisor_user_id, ids.supervisorA);

    await assign(db, ids.owner, cases.two, ids.brokerA, ids.supervisorA, "Initial second assignment");
    await assign(db, ids.owner, cases.four, ids.brokerA, ids.supervisorA, "Initial fourth assignment");
    await assign(db, ids.owner, cases.one, ids.brokerB, ids.supervisorB, "Approved transfer to another team", ids.brokerA);
    await assign(db, ids.supervisorA, cases.two, ids.brokerB, ids.supervisorA, "Supervisor reassignment", ids.brokerA);

    await assert.rejects(assign(db, ids.supervisorA, cases.one, ids.brokerA, ids.supervisorA, "Attempt outside current supervision", ids.brokerB), /current direct supervision|insufficient_privilege/i);
    await assert.rejects(assign(db, ids.supervisorB, cases.two, ids.brokerA, ids.supervisorB, "Attempt outside assigned team", ids.brokerB), /current direct supervision|insufficient_privilege/i);
    await assert.rejects(assign(db, ids.owner, cases.four, ids.pendingBroker, ids.supervisorA, "Pending profile is not eligible", ids.brokerA), /active profile and approved brokerage_agent role|check_violation/i);
    await assert.rejects(assign(db, ids.owner, cases.four, ids.brokerA, ids.brokerA, "Same person cannot supervise"), /different human users|check_violation/i);
    await assert.rejects(assign(db, ids.owner, cases.four, ids.brokerA, ids.supervisorA, "short"), /reason of at least 8 characters|invalid_parameter_value/i);
    await assert.rejects(assign(db, ids.owner, cases.closed, ids.brokerA, ids.supervisorA, "Closed case cannot be reassigned"), /Closed brokerage cases cannot be reassigned|check_violation/i);
    await assert.rejects(assign(db, ids.owner, cases.one, ids.brokerA, ids.supervisorB, "Stale assignment version", null), /changed concurrently|serialization_failure/i);
    await assert.rejects(assign(db, ids.ordinary, cases.four, ids.brokerB, ids.ordinary, "Unauthorized assignment"), /Only an assigned brokerage supervisor or platform administrator|insufficient_privilege/i);

    await db.exec(
      "INSERT INTO public.brokerage_viewings (case_id) VALUES ('" + cases.one + "'),('" + cases.two + "'),('" + cases.four + "');" +
      "INSERT INTO public.brokerage_offers (case_id, submitted_by, amount) VALUES " +
      "('" + cases.one + "','" + ids.client + "',100),('" + cases.two + "','" + ids.client + "',200),('" + cases.four + "','" + ids.client + "',300);" +
      "INSERT INTO public.brokerage_deals (id, case_id, agreed_amount) VALUES ('" + dealId + "','" + cases.one + "',1000),('" + dealTwoId + "','" + cases.two + "',2000),('" + dealFourId + "','" + cases.four + "',4000);" +
      "INSERT INTO public.brokerage_commissions (deal_id, payer_user_id, commission_amount) VALUES ('" + dealId + "','" + ids.client + "',50);"
    );

    const visibleCaseIds = async userId => asUser(db, userId, async () => {
      const result = await db.query("SELECT id FROM public.brokerage_cases ORDER BY id");
      return result.rows.map(row => row.id);
    });
    assert.deepEqual(await visibleCaseIds(ids.brokerA), [cases.four]);
    assert.deepEqual(await visibleCaseIds(ids.brokerB), [cases.one, cases.two]);
    assert.deepEqual(await visibleCaseIds(ids.supervisorA), [cases.two, cases.four]);
    assert.deepEqual(await visibleCaseIds(ids.supervisorB), [cases.one]);

    const visibleCount = async (userId, table) => asUser(db, userId, async () => {
      const result = await db.query("SELECT count(*)::int AS count FROM public." + table);
      return result.rows[0].count;
    });
    for (const table of ["brokerage_viewings", "brokerage_offers", "brokerage_deals"]) {
      assert.equal(await visibleCount(ids.brokerA, table), 1, "broker A scope on " + table);
      assert.equal(await visibleCount(ids.brokerB, table), 2, "broker B scope on " + table);
    }
    assert.equal(await visibleCount(ids.brokerA, "brokerage_case_assignment_events"), 1);
    assert.equal(await visibleCount(ids.supervisorA, "brokerage_case_assignment_events"), 3);
    assert.equal(await visibleCount(ids.supervisorB, "brokerage_case_assignment_events"), 2);
    assert.equal(await visibleCount(ids.finance, "brokerage_commissions"), 1);
    assert.equal(await visibleCount(ids.brokerB, "brokerage_commissions"), 0);

    const financeUpdate = await asUser(db, ids.finance, () => db.query("UPDATE public.brokerage_commissions SET status='paid' RETURNING id"));
    assert.equal(financeUpdate.rows.length, 0);
    const brokerUpdate = await asUser(db, ids.brokerB, () => db.query("UPDATE public.brokerage_cases SET status='won' WHERE id=$1 RETURNING id", [cases.one]));
    assert.equal(brokerUpdate.rows.length, 0);
    await assert.rejects(asUser(db, ids.brokerB, () => db.query("INSERT INTO public.brokerage_viewings (case_id) VALUES ($1)", [cases.one])), /row-level security|permission denied/i);

    await assert.rejects(db.query("UPDATE public.brokerage_case_assignment_events SET assignment_reason='tampered reason' WHERE id=$1", [first.rows[0].id]), /append-only|not permitted/i);
    await assert.rejects(asUser(db, ids.ordinary, () => db.query("SELECT * FROM public.assign_brokerage_case($1,$2,$3,$4,$5)", [cases.four,ids.brokerB,ids.supervisorA,"Anonymous must not assign",ids.brokerA]), "anon"), /permission denied|not authorized/i);
  } finally {
    await db.close();
  }
});
