import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { PGlite } from "@electric-sql/pglite";

const auditMigration = await readFile(
  new URL("../../supabase/migrations/20261212120000_brokerage_audit_event_history_v1.sql", import.meta.url),
  "utf8",
);
const lifecycleMigration = await readFile(
  new URL("../../supabase/migrations/20261212123000_brokerage_status_and_amount_guards_v1.sql", import.meta.url),
  "utf8",
);

const ids = {
  owner: "00000000-0000-4000-8000-000000000001",
  ordinary: "00000000-0000-4000-8000-000000000002",
  property: "10000000-0000-4000-8000-000000000001",
  propertyOwner: "10000000-0000-4000-8000-000000000002",
  case: "20000000-0000-4000-8000-000000000001",
  mandate: "30000000-0000-4000-8000-000000000001",
  viewing: "40000000-0000-4000-8000-000000000001",
  offer: "50000000-0000-4000-8000-000000000001",
  deal: "60000000-0000-4000-8000-000000000001",
  commission: "70000000-0000-4000-8000-000000000001",
};

async function createHarness() {
  const db = new PGlite();
  await db.exec(`
    CREATE ROLE anon NOLOGIN;
    CREATE ROLE authenticated NOLOGIN;
    CREATE SCHEMA auth;
    CREATE SCHEMA private;

    CREATE FUNCTION auth.uid()
    RETURNS uuid
    LANGUAGE sql
    STABLE
    AS $$ SELECT nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;

    GRANT USAGE ON SCHEMA auth, private TO anon, authenticated;
    GRANT EXECUTE ON FUNCTION auth.uid() TO anon, authenticated;

    CREATE FUNCTION private.is_platform_admin()
    RETURNS boolean
    LANGUAGE sql
    STABLE
    SECURITY DEFINER
    SET search_path = pg_catalog, auth, pg_temp
    AS $$ SELECT auth.uid() = '00000000-0000-4000-8000-000000000001'::uuid $$;

    GRANT EXECUTE ON FUNCTION private.is_platform_admin() TO authenticated;

    CREATE TABLE public.industrial_properties (
      id uuid PRIMARY KEY,
      title text
    );
    CREATE TABLE public.property_owners (
      id uuid PRIMARY KEY,
      display_name text
    );
    CREATE TABLE public.brokerage_cases (
      id uuid PRIMARY KEY,
      property_id uuid,
      client_user_id uuid,
      assigned_to uuid,
      request_type text NOT NULL DEFAULT 'purchase',
      requirements jsonb NOT NULL DEFAULT '{}'::jsonb,
      status text NOT NULL DEFAULT 'new',
      created_at timestamptz NOT NULL DEFAULT now(),
      updated_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE public.brokerage_mandates (
      id uuid PRIMARY KEY,
      property_id uuid,
      client_user_id uuid,
      mandate_type text,
      exclusivity text,
      commission_basis text,
      commission_value numeric,
      start_date date,
      end_date date,
      status text NOT NULL DEFAULT 'draft',
      created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE public.brokerage_viewings (
      id uuid PRIMARY KEY,
      case_id uuid NOT NULL REFERENCES public.brokerage_cases(id),
      scheduled_at timestamptz NOT NULL DEFAULT now(),
      location_notes text,
      status text NOT NULL DEFAULT 'scheduled',
      created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE public.brokerage_offers (
      id uuid PRIMARY KEY,
      case_id uuid NOT NULL REFERENCES public.brokerage_cases(id),
      amount numeric NOT NULL,
      currency char(3) NOT NULL DEFAULT 'EGP',
      terms_ar text,
      terms_en text,
      status text NOT NULL DEFAULT 'submitted',
      created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE public.brokerage_deals (
      id uuid PRIMARY KEY,
      case_id uuid NOT NULL UNIQUE REFERENCES public.brokerage_cases(id),
      agreed_amount numeric NOT NULL,
      currency char(3) NOT NULL DEFAULT 'EGP',
      closed_at timestamptz,
      agreement_reference text,
      status text NOT NULL DEFAULT 'pending',
      created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE public.brokerage_commissions (
      id uuid PRIMARY KEY,
      deal_id uuid NOT NULL REFERENCES public.brokerage_deals(id),
      commission_amount numeric NOT NULL,
      currency char(3) NOT NULL DEFAULT 'EGP',
      due_date date,
      status text NOT NULL DEFAULT 'pending',
      created_at timestamptz NOT NULL DEFAULT now()
    );
  `);

  await db.exec(auditMigration);
  await db.exec(lifecycleMigration);
  await db.query("SELECT set_config('request.jwt.claim.sub', $1, false)", [ids.owner]);
  return db;
}

async function asUser(db, userId, role, callback) {
  await db.query("SET ROLE " + role);
  await db.query("SELECT set_config('request.jwt.claim.sub', $1, false)", [userId]);
  try {
    return await callback();
  } finally {
    await db.query("RESET ROLE");
    await db.query("SELECT set_config('request.jwt.claim.sub', $1, false)", [ids.owner]);
  }
}

test("industrial brokerage lifecycle persists valid stages and immutable actor-attributed audit history", async () => {
  const db = await createHarness();
  try {
    await db.query("INSERT INTO public.industrial_properties (id, title) VALUES ($1, $2)", [ids.property, "Synthetic factory"]);
    await db.query("INSERT INTO public.property_owners (id, display_name) VALUES ($1, $2)", [ids.propertyOwner, "Synthetic owner"]);
    await db.query(
      "INSERT INTO public.brokerage_cases (id, property_id, client_user_id) VALUES ($1, $2, $3)",
      [ids.case, ids.property, ids.ordinary],
    );
    await db.query(
      "INSERT INTO public.brokerage_mandates (id, property_id, client_user_id, mandate_type, exclusivity, commission_basis, commission_value) VALUES ($1, $2, $3, 'sale', 'exclusive', 'percentage', 2.5)",
      [ids.mandate, ids.property, ids.ordinary],
    );
    await db.query(
      "INSERT INTO public.brokerage_viewings (id, case_id, location_notes) VALUES ($1, $2, 'Synthetic viewing location')",
      [ids.viewing, ids.case],
    );
    await db.query(
      "INSERT INTO public.brokerage_offers (id, case_id, amount, currency) VALUES ($1, $2, 1000000, 'EGP')",
      [ids.offer, ids.case],
    );
    await db.query(
      "INSERT INTO public.brokerage_deals (id, case_id, agreed_amount, currency) VALUES ($1, $2, 1000000, 'EGP')",
      [ids.deal, ids.case],
    );
    await db.query(
      "INSERT INTO public.brokerage_commissions (id, deal_id, commission_amount, currency) VALUES ($1, $2, 25000, 'EGP')",
      [ids.commission, ids.deal],
    );

    for (const status of ["qualified", "viewing", "offer", "negotiation", "won"]) {
      await db.query("UPDATE public.brokerage_cases SET status = $1 WHERE id = $2", [status, ids.case]);
    }
    await db.query("UPDATE public.brokerage_mandates SET status = 'active' WHERE id = $1", [ids.mandate]);
    await db.query("UPDATE public.brokerage_mandates SET status = 'completed' WHERE id = $1", [ids.mandate]);
    await db.query("UPDATE public.brokerage_viewings SET status = 'completed' WHERE id = $1", [ids.viewing]);
    await db.query("UPDATE public.brokerage_offers SET status = 'countered' WHERE id = $1", [ids.offer]);
    await db.query("UPDATE public.brokerage_offers SET status = 'accepted' WHERE id = $1", [ids.offer]);
    await db.query("UPDATE public.brokerage_deals SET status = 'completed', closed_at = now() WHERE id = $1", [ids.deal]);
    await db.query("UPDATE public.brokerage_commissions SET status = 'invoiced' WHERE id = $1", [ids.commission]);
    await db.query("UPDATE public.brokerage_commissions SET status = 'paid' WHERE id = $1", [ids.commission]);

    const states = await db.query(`
      SELECT
        (SELECT status FROM public.brokerage_cases WHERE id = '20000000-0000-4000-8000-000000000001') AS case_status,
        (SELECT status FROM public.brokerage_mandates WHERE id = '30000000-0000-4000-8000-000000000001') AS mandate_status,
        (SELECT status FROM public.brokerage_viewings WHERE id = '40000000-0000-4000-8000-000000000001') AS viewing_status,
        (SELECT status FROM public.brokerage_offers WHERE id = '50000000-0000-4000-8000-000000000001') AS offer_status,
        (SELECT status FROM public.brokerage_deals WHERE id = '60000000-0000-4000-8000-000000000001') AS deal_status,
        (SELECT status FROM public.brokerage_commissions WHERE id = '70000000-0000-4000-8000-000000000001') AS commission_status
    `);
    assert.deepEqual(states.rows[0], {
      case_status: "won",
      mandate_status: "completed",
      viewing_status: "completed",
      offer_status: "accepted",
      deal_status: "completed",
      commission_status: "paid",
    });

    const audit = await db.query(
      "SELECT count(*)::int AS total, count(*) FILTER (WHERE actor_user_id = $1)::int AS attributed FROM public.brokerage_audit_events",
      [ids.owner],
    );
    assert.equal(audit.rows[0].total, 21);
    assert.equal(audit.rows[0].attributed, 21);

    const snapshots = await db.query(
      "SELECT before_data, after_data FROM public.brokerage_audit_events WHERE entity_table = 'brokerage_cases' AND action = 'UPDATE' ORDER BY id",
    );
    assert.equal(snapshots.rows.length, 5);
    assert.equal(snapshots.rows[0].before_data.status, "new");
    assert.equal(snapshots.rows[0].after_data.status, "qualified");
    assert.equal(snapshots.rows[4].after_data.status, "won");

    await assert.rejects(
      db.query("UPDATE public.brokerage_audit_events SET action = 'DELETE' WHERE id = 1"),
      /append-only/i,
    );
    await assert.rejects(
      db.query("DELETE FROM public.brokerage_audit_events WHERE id = 1"),
      /append-only/i,
    );

    const ownerVisible = await asUser(db, ids.owner, "authenticated", () =>
      db.query("SELECT count(*)::int AS total FROM public.brokerage_audit_events"),
    );
    assert.equal(ownerVisible.rows[0].total, 21);

    const ordinaryVisible = await asUser(db, ids.ordinary, "authenticated", () =>
      db.query("SELECT count(*)::int AS total FROM public.brokerage_audit_events"),
    );
    assert.equal(ordinaryVisible.rows[0].total, 0);

    await assert.rejects(
      asUser(db, ids.ordinary, "anon", () =>
        db.query("SELECT count(*) FROM public.brokerage_audit_events"),
      ),
      /permission denied/i,
    );
  } finally {
    await db.close();
  }
});

test("brokerage lifecycle rejects skipped or reversed status transitions", async () => {
  const db = await createHarness();
  try {
    await db.query("INSERT INTO public.brokerage_cases (id) VALUES ($1)", [ids.case]);
    await db.query("UPDATE public.brokerage_cases SET status = 'qualified' WHERE id = $1", [ids.case]);
    await assert.rejects(
      db.query("UPDATE public.brokerage_cases SET status = 'won' WHERE id = $1", [ids.case]),
      /Invalid brokerage_cases status transition/i,
    );
    await db.query("INSERT INTO public.brokerage_viewings (id, case_id, status) VALUES ($1, $2, 'scheduled')", [ids.viewing, ids.case]);
    await db.query("UPDATE public.brokerage_viewings SET status = 'completed' WHERE id = $1", [ids.viewing]);
    await assert.rejects(
      db.query("UPDATE public.brokerage_viewings SET status = 'scheduled' WHERE id = $1", [ids.viewing]),
      /Invalid brokerage_viewings status transition/i,
    );
    await db.query("INSERT INTO public.brokerage_offers (id, case_id, amount) VALUES ($1, $2, 10)", [ids.offer, ids.case]);
    await db.query("UPDATE public.brokerage_offers SET status = 'accepted' WHERE id = $1", [ids.offer]);
    await assert.rejects(
      db.query("UPDATE public.brokerage_offers SET status = 'submitted' WHERE id = $1", [ids.offer]),
      /Invalid brokerage_offers status transition/i,
    );
  } finally {
    await db.close();
  }
});

test("brokerage financial records reject zero and negative amounts at the database boundary", async () => {
  const db = await createHarness();
  try {
    await db.query("INSERT INTO public.brokerage_cases (id) VALUES ($1)", [ids.case]);
    await db.query("INSERT INTO public.brokerage_deals (id, case_id, agreed_amount) VALUES ($1, $2, 100)", [ids.deal, ids.case]);
    await assert.rejects(
      db.query("INSERT INTO public.brokerage_offers (id, case_id, amount) VALUES ($1, $2, 0)", [ids.offer, ids.case]),
      /check constraint/i,
    );
    await assert.rejects(
      db.query("INSERT INTO public.brokerage_deals (id, case_id, agreed_amount) VALUES ($1, $2, -1)", ["60000000-0000-4000-8000-000000000002", "20000000-0000-4000-8000-000000000002"]),
      /check constraint|foreign key/i,
    );
    await assert.rejects(
      db.query("INSERT INTO public.brokerage_commissions (id, deal_id, commission_amount) VALUES ($1, $2, 0)", [ids.commission, ids.deal]),
      /check constraint/i,
    );
  } finally {
    await db.close();
  }
});
