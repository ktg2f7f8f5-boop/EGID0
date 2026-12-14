import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { PGlite } from "@electric-sql/pglite";

const migrations = await Promise.all([
  "20261212120000_brokerage_audit_event_history_v1.sql",
  "20261212123000_brokerage_status_and_amount_guards_v1.sql",
  "20261212160000_brokerage_commission_payment_ledger_v1.sql",
  "20261212200000_brokerage_commission_status_transition_rpc_v1.sql",
].map((name) => readFile(new URL(`../../supabase/migrations/${name}`, import.meta.url), "utf8")));

const ids = {
  owner: "00000000-0000-4000-8000-000000000001", finance: "00000000-0000-4000-8000-000000000002", client: "00000000-0000-4000-8000-000000000003",
  property: "10000000-0000-4000-8000-000000000001",
  propertyOwner: "10000000-0000-4000-8000-000000000002",
  case: "20000000-0000-4000-8000-000000000001",
  mandate: "30000000-0000-4000-8000-000000000001",
  viewing: "40000000-0000-4000-8000-000000000001",
  offer: "50000000-0000-4000-8000-000000000001",
  deal: "60000000-0000-4000-8000-000000000001",
  commission: "70000000-0000-4000-8000-000000000001",
};

async function setup() {
  const db = new PGlite();
  await db.exec(`
    CREATE ROLE anon NOLOGIN;
    CREATE ROLE authenticated NOLOGIN;
    CREATE SCHEMA auth;
    CREATE SCHEMA private;
    CREATE TABLE auth.users (id uuid PRIMARY KEY);
    CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE
      AS $$ SELECT nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
    CREATE TABLE public.user_roles (user_id uuid NOT NULL, role text NOT NULL);
    CREATE FUNCTION private.is_platform_admin() RETURNS boolean
      LANGUAGE sql STABLE SECURITY DEFINER
      SET search_path = pg_catalog, auth, pg_temp
      AS $$ SELECT auth.uid() = '00000000-0000-4000-8000-000000000001'::uuid $$;
    CREATE FUNCTION private.has_current_egid_role(p_role text) RETURNS boolean
      LANGUAGE sql STABLE SECURITY DEFINER
      SET search_path = pg_catalog, public, auth, pg_temp
      AS $$ SELECT EXISTS (SELECT 1 FROM public.user_roles ur WHERE ur.user_id = auth.uid() AND ur.role = p_role) $$;
    GRANT USAGE ON SCHEMA auth, private TO anon, authenticated;
    GRANT EXECUTE ON FUNCTION auth.uid(), private.is_platform_admin(), private.has_current_egid_role(text) TO anon, authenticated;

    CREATE TABLE public.industrial_properties (id uuid PRIMARY KEY, title text);
    CREATE TABLE public.property_owners (id uuid PRIMARY KEY, display_name text);
    CREATE TABLE public.brokerage_cases (
      id uuid PRIMARY KEY, property_id uuid, client_user_id uuid, assigned_to uuid,
      request_type text NOT NULL DEFAULT 'purchase', requirements jsonb NOT NULL DEFAULT '{}'::jsonb,
      status text NOT NULL DEFAULT 'new', created_at timestamptz NOT NULL DEFAULT now(),
      updated_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE public.brokerage_mandates (
      id uuid PRIMARY KEY, property_id uuid, client_user_id uuid, mandate_type text,
      exclusivity text, commission_basis text, commission_value numeric, start_date date,
      end_date date, status text NOT NULL DEFAULT 'draft', created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE public.brokerage_viewings (
      id uuid PRIMARY KEY, case_id uuid NOT NULL REFERENCES public.brokerage_cases(id),
      scheduled_at timestamptz NOT NULL DEFAULT now(), location_notes text,
      status text NOT NULL DEFAULT 'scheduled', created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE public.brokerage_offers (
      id uuid PRIMARY KEY, case_id uuid NOT NULL REFERENCES public.brokerage_cases(id),
      amount numeric NOT NULL, currency char(3) NOT NULL DEFAULT 'EGP', terms_ar text,
      terms_en text, status text NOT NULL DEFAULT 'submitted', created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE public.brokerage_deals (
      id uuid PRIMARY KEY, case_id uuid NOT NULL UNIQUE REFERENCES public.brokerage_cases(id),
      agreed_amount numeric NOT NULL, currency char(3) NOT NULL DEFAULT 'EGP',
      closed_at timestamptz, agreement_reference text, status text NOT NULL DEFAULT 'pending',
      created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE public.brokerage_commissions (
      id uuid PRIMARY KEY, deal_id uuid NOT NULL REFERENCES public.brokerage_deals(id),
      commission_amount numeric(18,2) NOT NULL CHECK (commission_amount > 0),
      currency char(3) NOT NULL DEFAULT 'EGP', due_date date,
      status text NOT NULL DEFAULT 'pending', created_at timestamptz NOT NULL DEFAULT now()
    );
    GRANT SELECT, UPDATE ON public.brokerage_commissions TO authenticated;
    INSERT INTO auth.users (id) VALUES ('00000000-0000-4000-8000-000000000001'), ('00000000-0000-4000-8000-000000000002'), ('00000000-0000-4000-8000-000000000003');
    INSERT INTO public.user_roles (user_id, role) VALUES ('00000000-0000-4000-8000-000000000002', 'finance'), ('00000000-0000-4000-8000-000000000003', 'client');
  `);
  for (const migration of migrations) await db.exec(migration);
  await db.query("SELECT set_config('request.jwt.claim.sub', $1, false)", [ids.owner]);
  return db;
}

async function asUser(db, userId, role, callback) {
  await db.query("SET ROLE " + role);
  await db.query("SELECT set_config('request.jwt.claim.sub', $1, false)", [userId]);
  try { return await callback(); }
  finally {
    await db.query("RESET ROLE");
    await db.query("SELECT set_config('request.jwt.claim.sub', $1, false)", [ids.owner]);
  }
}

test("single industrial brokerage journey links mandate, viewing, accepted offer, deal and evidenced commission settlement", async () => {
  const db = await setup();
  try {
    await db.query("INSERT INTO public.industrial_properties (id, title) VALUES ($1, $2)", [ids.property, "Synthetic factory"]);
    await db.query("INSERT INTO public.property_owners (id, display_name) VALUES ($1, $2)", [ids.propertyOwner, "Synthetic owner"]);
    await db.query("INSERT INTO public.brokerage_cases (id, property_id, client_user_id) VALUES ($1, $2, $3)", [ids.case, ids.property, ids.client]);
    await db.query("INSERT INTO public.brokerage_mandates (id, property_id, client_user_id, mandate_type, exclusivity, commission_basis, commission_value) VALUES ($1, $2, $3, 'sale', 'exclusive', 'percentage', 2.5)", [ids.mandate, ids.property, ids.client]);

    for (const status of ["qualified", "viewing", "offer", "negotiation", "won"]) {
      await db.query("UPDATE public.brokerage_cases SET status = $1 WHERE id = $2", [status, ids.case]);
    }
    await db.query("UPDATE public.brokerage_mandates SET status = 'active' WHERE id = $1", [ids.mandate]);
    await db.query("INSERT INTO public.brokerage_viewings (id, case_id, location_notes) VALUES ($1, $2, 'Synthetic viewing')", [ids.viewing, ids.case]);
    await db.query("UPDATE public.brokerage_viewings SET status = 'completed' WHERE id = $1", [ids.viewing]);
    await db.query("INSERT INTO public.brokerage_offers (id, case_id, amount, currency) VALUES ($1, $2, 1000000, 'EGP')", [ids.offer, ids.case]);
    await db.query("UPDATE public.brokerage_offers SET status = 'countered' WHERE id = $1", [ids.offer]);
    await db.query("UPDATE public.brokerage_offers SET status = 'accepted' WHERE id = $1", [ids.offer]);
    await db.query("UPDATE public.brokerage_mandates SET status = 'completed' WHERE id = $1", [ids.mandate]);
    await db.query("INSERT INTO public.brokerage_deals (id, case_id, agreed_amount, currency, agreement_reference) VALUES ($1, $2, 1000000, 'EGP', 'SYNTHETIC-DEAL-001')", [ids.deal, ids.case]);
    await db.query("UPDATE public.brokerage_deals SET status = 'completed', closed_at = now() WHERE id = $1", [ids.deal]);
    await db.query("INSERT INTO public.brokerage_commissions (id, deal_id, commission_amount, currency) VALUES ($1, $2, 25000, 'EGP')", [ids.commission, ids.deal]);

    await asUser(db, ids.finance, "authenticated", async () => {
      await db.query("SELECT * FROM public.transition_brokerage_commission_status($1, 'pending', 'invoiced', 'Invoice issued for completed industrial deal')", [ids.commission]);
      await db.query("SELECT * FROM public.record_brokerage_commission_payment($1, 10000, 'EGP', 'BANK-REF-001', 'private://receipt-001', now())", [ids.commission]);
      const partial = await db.query("SELECT status FROM public.brokerage_commissions WHERE id = $1", [ids.commission]);
      assert.equal(partial.rows[0].status, "invoiced");
      await assert.rejects(db.query("UPDATE public.brokerage_commissions SET status = 'paid' WHERE id = $1", [ids.commission]), /exact matching receipt evidence|permission denied for table brokerage_commissions/i);
      await db.query("SELECT * FROM public.record_brokerage_commission_payment($1, 15000, 'EGP', 'BANK-REF-002', 'private://receipt-002', now())", [ids.commission]);
    });

    const finalState = await db.query(`
      SELECT
        (SELECT status FROM public.brokerage_cases WHERE id = $1) AS case_status,
        (SELECT status FROM public.brokerage_mandates WHERE id = $2) AS mandate_status,
        (SELECT status FROM public.brokerage_viewings WHERE id = $3) AS viewing_status,
        (SELECT status FROM public.brokerage_offers WHERE id = $4) AS offer_status,
        (SELECT status FROM public.brokerage_deals WHERE id = $5) AS deal_status,
        (SELECT status FROM public.brokerage_commissions WHERE id = $6) AS commission_status,
        (SELECT count(*)::int FROM public.brokerage_commission_payment_events WHERE commission_id = $6) AS receipt_count,
        (SELECT sum(amount)::numeric FROM public.brokerage_commission_payment_events WHERE commission_id = $6) AS receipt_total
    `, [ids.case, ids.mandate, ids.viewing, ids.offer, ids.deal, ids.commission]);
    assert.deepEqual(finalState.rows[0], {
      case_status: "won", mandate_status: "completed", viewing_status: "completed",
      offer_status: "accepted", deal_status: "completed", commission_status: "paid",
      receipt_count: 2, receipt_total: "25000.00",
    });

    const evidence = await db.query("SELECT recorded_by, payment_reference FROM public.brokerage_commission_payment_events WHERE commission_id = $1 ORDER BY payment_reference", [ids.commission]);
    assert.equal(evidence.rows.length, 2);
    assert.ok(evidence.rows.every((row) => row.recorded_by === ids.finance));
    await assert.rejects(db.query("UPDATE public.brokerage_commission_payment_events SET payment_reference = 'ALTERED' WHERE commission_id = $1", [ids.commission]), /append-only/i);
    const paidAudit = await db.query("SELECT actor_user_id FROM public.brokerage_audit_events WHERE entity_table = 'brokerage_commissions' AND action = 'UPDATE' ORDER BY id DESC LIMIT 1");
    assert.equal(paidAudit.rows[0].actor_user_id, ids.finance);
  } finally {
    await db.close();
  }
});
