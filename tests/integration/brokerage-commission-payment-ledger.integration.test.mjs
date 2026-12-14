import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { PGlite } from "@electric-sql/pglite";
const migration = await readFile(new URL("../../supabase/migrations/20261212160000_brokerage_commission_payment_ledger_v1.sql", import.meta.url), "utf8");
const ids = {"owner":"00000000-0000-4000-8000-000000000001","finance":"00000000-0000-4000-8000-000000000002","client":"00000000-0000-4000-8000-000000000003","deal":"60000000-0000-4000-8000-000000000001","commission":"70000000-0000-4000-8000-000000000001"};
async function setup() {
 const db = new PGlite();
 await db.exec(`
 CREATE ROLE anon NOLOGIN; CREATE ROLE authenticated NOLOGIN; CREATE ROLE egid_payment_ledger_owner NOLOGIN;
 CREATE SCHEMA auth; CREATE SCHEMA private;
 CREATE TABLE auth.users (id uuid PRIMARY KEY);
 CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
 CREATE TABLE public.user_roles (user_id uuid NOT NULL, role text NOT NULL);
 CREATE FUNCTION private.is_platform_admin() RETURNS boolean LANGUAGE sql STABLE AS $$ SELECT auth.uid() = '00000000-0000-4000-8000-000000000001'::uuid $$;
 CREATE OR REPLACE FUNCTION private.has_current_egid_role(p_role text)
 RETURNS boolean
 LANGUAGE sql
 STABLE
 SECURITY DEFINER
 SET search_path = pg_catalog, public, auth, pg_temp
 AS $$
   SELECT EXISTS (
     SELECT 1
     FROM public.user_roles ur
     WHERE ur.user_id = auth.uid()
       AND ur.role = p_role
   );
 $$;
 GRANT USAGE ON SCHEMA auth, private TO anon, authenticated;
 GRANT EXECUTE ON FUNCTION auth.uid(), private.is_platform_admin(), private.has_current_egid_role(text) TO anon, authenticated;
 CREATE TABLE public.brokerage_deals (id uuid PRIMARY KEY);
 CREATE TABLE public.brokerage_commissions (id uuid PRIMARY KEY, deal_id uuid NOT NULL REFERENCES public.brokerage_deals(id), commission_amount numeric(18,2) NOT NULL CHECK(commission_amount>0), currency char(3) NOT NULL DEFAULT 'EGP', due_date date, status text NOT NULL DEFAULT 'pending');
 GRANT SELECT, UPDATE ON public.brokerage_commissions TO authenticated;
 INSERT INTO auth.users VALUES ('00000000-0000-4000-8000-000000000001'),('00000000-0000-4000-8000-000000000002'),('00000000-0000-4000-8000-000000000003');
 INSERT INTO public.user_roles VALUES ('00000000-0000-4000-8000-000000000002','finance'),('00000000-0000-4000-8000-000000000003','client');
 INSERT INTO public.brokerage_deals VALUES ('60000000-0000-4000-8000-000000000001');
 INSERT INTO public.brokerage_commissions(id,deal_id,commission_amount,currency) VALUES ('70000000-0000-4000-8000-000000000001','60000000-0000-4000-8000-000000000001',25000,'EGP');
 `);
 await db.exec(migration);
 // Model the migration's SECURITY DEFINER boundary explicitly in PGlite.
 // Keep application roles narrow; only the non-login function owner receives
 // the table privileges required by the payment RPC and its guard trigger.
 await db.exec(`
  -- Supabase migrations create SECURITY DEFINER functions under the postgres owner,
  -- which bypasses RLS. Model that function-owner boundary without widening app roles.
  ALTER ROLE egid_payment_ledger_owner BYPASSRLS;
  GRANT USAGE ON SCHEMA public, private, auth TO egid_payment_ledger_owner;
  GRANT EXECUTE ON FUNCTION auth.uid() TO egid_payment_ledger_owner;
  GRANT SELECT, UPDATE ON public.brokerage_commissions TO egid_payment_ledger_owner;
  GRANT SELECT, INSERT ON public.brokerage_commission_payment_events TO egid_payment_ledger_owner;
  ALTER FUNCTION public.record_brokerage_commission_payment(uuid,numeric,text,text,text,timestamptz) OWNER TO egid_payment_ledger_owner;
  ALTER FUNCTION private.guard_brokerage_commission_paid_transition() OWNER TO egid_payment_ledger_owner;
 `);
 return db;
}
async function asUser(db,userId,role,fn) {
 await db.query("SET ROLE "+role); await db.query("SELECT set_config('request.jwt.claim.sub',$1,false)",[userId]);
 try{return await fn();} finally {await db.query("RESET ROLE"); await db.query("SELECT set_config('request.jwt.claim.sub',$1,false)",[ids.owner]);}
}
async function record(db,amount,options={}) {
 return db.query("SELECT * FROM public.record_brokerage_commission_payment($1,$2,$3,$4,$5,now())",[
 ids.commission,amount,options.currency??"EGP",options.reference??"BANK-REF-001",options.evidence??"private://receipt-001"]);
}
test("partial evidenced receipts settle commission only at exact full amount",async()=>{
 const db=await setup(); try {
  await asUser(db,ids.owner,"authenticated",async()=>{
   await assert.rejects(db.query("UPDATE public.brokerage_commissions SET status = 'paid' WHERE id = $1",[ids.commission]),/exact matching receipt evidence/i);
  });
  await asUser(db,ids.finance,"authenticated",async()=>{
   await record(db,10000,{reference:"BANK-REF-001",evidence:"private://receipt-001"});
   assert.equal((await db.query("SELECT status FROM public.brokerage_commissions WHERE id=$1",[ids.commission])).rows[0].status,"invoiced");
   await record(db,15000,{reference:"BANK-REF-002",evidence:"private://receipt-002"});
   assert.equal((await db.query("SELECT status FROM public.brokerage_commissions WHERE id=$1",[ids.commission])).rows[0].status,"paid");
  });
  const result=await db.query("SELECT count(*)::int AS total,sum(amount)::numeric AS amount FROM public.brokerage_commission_payment_events");
  assert.equal(result.rows[0].total,2); assert.equal(Number(result.rows[0].amount),25000);
 } finally {await db.close();}
});
test("unauthorized users, wrong currency, invalid evidence and overpayment are rejected",async()=>{
 const db=await setup(); try {
  await asUser(db,ids.client,"authenticated",async()=>assert.rejects(record(db,1000),/Finance role or platform administrator required/i));
  await asUser(db,ids.finance,"authenticated",async()=>{
   await assert.rejects(record(db,1000,{currency:"USD"}),/currency must match/i);
   await assert.rejects(record(db,1000,{evidence:"x"}),/evidence reference/i);
   await record(db,20000);
   await assert.rejects(record(db,5001),/exceeds the outstanding commission balance/i);
  });
 } finally {await db.close();}
});
test("payment evidence is append-only and unavailable to anonymous users",async()=>{
 const db=await setup(); try {
  await asUser(db,ids.owner,"authenticated",async()=>record(db,25000));
  await assert.rejects(db.query("UPDATE public.brokerage_commission_payment_events SET payment_reference='changed' WHERE commission_id=$1",[ids.commission]),/append-only/i);
  await assert.rejects(db.query("DELETE FROM public.brokerage_commission_payment_events WHERE commission_id=$1",[ids.commission]),/append-only/i);
  await assert.rejects(asUser(db,ids.client,"anon",()=>db.query("SELECT * FROM public.brokerage_commission_payment_events")),/permission denied/i);
  const finance=await asUser(db,ids.finance,"authenticated",()=>db.query("SELECT count(*)::int AS total FROM public.brokerage_commission_payment_events"));
  assert.equal(finance.rows[0].total,1);
 } finally {await db.close();}
});
