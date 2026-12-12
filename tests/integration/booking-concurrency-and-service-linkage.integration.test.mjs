import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { PGlite } from "@electric-sql/pglite";

const bookingMigration = await readFile(new URL("../../supabase/migrations/20261212180000_booking_concurrency_atomic_v1.sql", import.meta.url), "utf8");
const serviceMigration = await readFile(new URL("../../supabase/migrations/20261212190000_service_request_project_linkage_v1.sql", import.meta.url), "utf8");
const ids = {
  owner: "00000000-0000-4000-8000-000000000001",
  client: "00000000-0000-4000-8000-000000000002",
  assigned: "00000000-0000-4000-8000-000000000003",
  project: "10000000-0000-4000-8000-000000000001",
  request: "20000000-0000-4000-8000-000000000001",
  expert: "30000000-0000-4000-8000-000000000001",
};

async function harness() {
  const db = new PGlite();
  await db.exec(`
    CREATE ROLE anon NOLOGIN;
    CREATE ROLE authenticated NOLOGIN;
    CREATE SCHEMA auth;
    CREATE SCHEMA private;
    CREATE TABLE auth.users (id uuid PRIMARY KEY);
    CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS
      $$ SELECT nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
    CREATE FUNCTION private.is_platform_admin() RETURNS boolean LANGUAGE sql STABLE AS
      $$ SELECT auth.uid() = '${ids.owner}'::uuid $$;
    CREATE TABLE public.user_roles (user_id uuid NOT NULL, role text NOT NULL);
    CREATE FUNCTION private.has_current_egid_role(p_role text) RETURNS boolean
      LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, auth, pg_temp
      AS $$ SELECT EXISTS (SELECT 1 FROM public.user_roles WHERE user_id=auth.uid() AND role=p_role) $$;
    GRANT USAGE ON SCHEMA auth, private TO anon, authenticated;
    GRANT EXECUTE ON FUNCTION auth.uid(), private.is_platform_admin(), private.has_current_egid_role(text) TO authenticated;
    INSERT INTO auth.users VALUES ('${ids.owner}'),('${ids.client}'),('${ids.assigned}'),('${ids.expert}');
    INSERT INTO public.user_roles VALUES ('${ids.assigned}','expert'),('${ids.expert}','expert'),('${ids.owner}','operations');

    CREATE TABLE public.projects (id uuid PRIMARY KEY);
    INSERT INTO public.projects VALUES ('${ids.project}');
    CREATE TABLE public.service_requests (
      id uuid PRIMARY KEY,
      requester_user_id uuid NOT NULL REFERENCES auth.users(id),
      status text NOT NULL DEFAULT 'submitted'
    );
    INSERT INTO public.service_requests(id,requester_user_id) VALUES ('${ids.request}','${ids.client}');
    GRANT SELECT, UPDATE ON public.service_requests TO authenticated;

    CREATE TABLE public.bookings (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      client_user_id uuid NOT NULL REFERENCES auth.users(id),
      expert_user_id uuid REFERENCES auth.users(id),
      starts_at timestamptz NOT NULL,
      duration_minutes integer NOT NULL CHECK (duration_minutes BETWEEN 15 AND 240),
      commission_rate numeric NOT NULL CHECK (commission_rate BETWEEN 0 AND 100),
      payment_status text NOT NULL DEFAULT 'awaiting_transfer',
      booking_status text NOT NULL DEFAULT 'requested',
      session_amount numeric,
      currency char(3) NOT NULL DEFAULT 'EGP',
      created_at timestamptz NOT NULL DEFAULT now()
    );
    GRANT INSERT, SELECT, UPDATE ON public.bookings TO authenticated;
  `);
  await db.exec(bookingMigration);
  await db.exec(serviceMigration);
  await db.query("UPDATE public.service_requests SET assigned_user_id=$1 WHERE id=$2", [ids.assigned, ids.request]);
  // Start every test with an anonymous JWT context; authenticated tests opt in via asUser().
  await db.query("SELECT set_config('request.jwt.claim.sub','',false)");
  return db;
}

async function asUser(db, userId, callback) {
  let roleApplied = false;
  try {
    await db.query("SELECT set_config('request.jwt.claim.sub','',false)");
    await db.query("SET ROLE authenticated");
    roleApplied = true;
    await db.query("SELECT set_config('request.jwt.claim.sub',$1,false)", [userId]);
    return await callback();
  } finally {
    if (roleApplied) await db.query("RESET ROLE");
    await db.query("SELECT set_config('request.jwt.claim.sub','',false)");
  }
}

test("atomic booking rejects overlapping intervals for one EGID resource but permits other resources", async () => {
  const db = await harness();
  try {
    const start = new Date(Date.now() + 86_400_000).toISOString();
    await asUser(db, ids.client, async () => {
      const first = await db.query(
        "SELECT * FROM public.create_booking_atomic($1,60,NULL,'consultation','egid-room-1',15)", [start],
      );
      assert.equal(first.rows[0].booking_status, "requested");
      await assert.rejects(
        db.query("SELECT * FROM public.create_booking_atomic($1,60,NULL,'consultation','egid-room-1',15)", [new Date(new Date(start).getTime()+30*60_000).toISOString()]),
        /conflicts with an existing active booking/i,
      );
      const otherResource = await db.query(
        "SELECT * FROM public.create_booking_atomic($1,60,NULL,'consultation','egid-room-2',15)", [start],
      );
      assert.equal(otherResource.rows[0].resource_key, "egid-room-2");
    });
  } finally { await db.close(); }
});

test("expert bookings conflict by expert identity and cancelled/rejected bookings do not block", async () => {
  const db = await harness();
  try {
    const start = new Date(Date.now() + 172_800_000).toISOString();
    await asUser(db, ids.client, async () => {
      await db.query("SELECT * FROM public.create_booking_atomic($1,60,$2,'consultation',NULL,15)", [start, ids.expert]);
      await assert.rejects(
        db.query("SELECT * FROM public.create_booking_atomic($1,30,$2,'consultation',NULL,15)", [new Date(new Date(start).getTime()+15*60_000).toISOString(), ids.expert]),
        /conflicts with an existing active booking/i,
      );
    });

    // Seed lifecycle states as the test database owner. The booking lifecycle
    // authorization is covered by its own RPC/RLS contracts; this test isolates
    // whether inactive states release the expert's calendar slot.
    await db.query("UPDATE public.bookings SET booking_status='cancelled' WHERE expert_user_id=$1", [ids.expert]);
    await asUser(db, ids.client, async () => {
      const replacement = await db.query("SELECT * FROM public.create_booking_atomic($1,60,$2,'consultation',NULL,15)", [start, ids.expert]);
      assert.equal(replacement.rows[0].expert_user_id, ids.expert);
    });

    await db.query("UPDATE public.bookings SET booking_status='rejected' WHERE expert_user_id=$1", [ids.expert]);
    await asUser(db, ids.client, async () => {
      const afterRejection = await db.query("SELECT * FROM public.create_booking_atomic($1,60,$2,'consultation',NULL,15)", [start, ids.expert]);
      assert.equal(afterRejection.rows[0].expert_user_id, ids.expert);
    });
  } finally { await db.close(); }
});

test("booking RPC rejects unauthenticated, past and invalid-duration requests", async () => {
  const db = await harness();
  try {
    const futureStart = new Date(Date.now() + 86_400_000).toISOString();
    await db.query("SET ROLE authenticated");
    try {
      await db.query("SELECT set_config('request.jwt.claim.sub','',false)");
      await assert.rejects(
        db.query("SELECT * FROM public.create_booking_atomic($1,60,NULL,'consultation',NULL,15)", [futureStart]),
        /Authenticated client required/i,
      );
    } finally {
      await db.query("RESET ROLE");
      await db.query("SELECT set_config('request.jwt.claim.sub','',false)");
    }
    await asUser(db, ids.client, async () => {
      await assert.rejects(db.query("SELECT * FROM public.create_booking_atomic(now()-interval '1 hour',60,NULL,'consultation',NULL,15)"), /future booking start/i);
      await assert.rejects(db.query("SELECT * FROM public.create_booking_atomic(now()+interval '1 day',10,NULL,'consultation',NULL,15)"), /between 15 and 240/i);
    });
  } finally { await db.close(); }
});

test("service request linkage validates responsibility, cost and project foreign key", async () => {
  const db = await harness();
  try {
    const valid = await db.query(
      "UPDATE public.service_requests SET project_id=$1,responsibility_owner='egid',assigned_user_id=$2,estimated_cost=12500,currency='EGP',target_date=current_date+7 WHERE id=$3 RETURNING *",
      [ids.project, ids.assigned, ids.request],
    );
    assert.equal(valid.rows[0].responsibility_owner, "egid");
    assert.equal(Number(valid.rows[0].estimated_cost), 12500);
    await assert.rejects(
      db.query("UPDATE public.service_requests SET responsibility_owner='unknown' WHERE id=$1", [ids.request]),
      /check constraint/i,
    );
    await assert.rejects(
      db.query("UPDATE public.service_requests SET estimated_cost=-1 WHERE id=$1", [ids.request]),
      /check constraint/i,
    );
    await assert.rejects(
      db.query("UPDATE public.service_requests SET project_id=$1 WHERE id=$2", ["10000000-0000-4000-8000-000000000099", ids.request]),
      /foreign key/i,
    );
  } finally { await db.close(); }
});

test("service request documents are visible only to the owner, assignee or operations", async () => {
  const db = await harness();
  try {
    await db.query(
      "INSERT INTO public.service_request_documents(service_request_id,uploaded_by,document_name,storage_path,mime_type,file_size_bytes) VALUES ($1,$2,'brief.pdf','private/brief.pdf','application/pdf',1024)",
      [ids.request, ids.client],
    );
    const ownerRows = await asUser(db, ids.client, () => db.query("SELECT count(*)::int AS n FROM public.service_request_documents"));
    assert.equal(ownerRows.rows[0].n, 1);
    const assignedRows = await asUser(db, ids.assigned, () => db.query("SELECT count(*)::int AS n FROM public.service_request_documents"));
    assert.equal(assignedRows.rows[0].n, 1);
    const stranger = "00000000-0000-4000-8000-000000000004";
    await db.query("INSERT INTO auth.users VALUES ($1)", [stranger]);
    const strangerRows = await asUser(db, stranger, () => db.query("SELECT count(*)::int AS n FROM public.service_request_documents"));
    assert.equal(strangerRows.rows[0].n, 0);
    await assert.rejects(
      asUser(db, stranger, () => db.query(
        "INSERT INTO public.service_request_documents(service_request_id,uploaded_by,document_name,storage_path) VALUES ($1,$2,'x.pdf','private/x.pdf')",
        [ids.request, stranger],
      )),
      /row-level security policy/i,
    );
  } finally { await db.close(); }
});

test("simultaneous requests for the same resource and interval yield exactly one booking", async () => {
  const db = await harness();
  try {
    const start = new Date(Date.now() + 259_200_000).toISOString();
    const results = await asUser(db, ids.client, () => Promise.allSettled([
      db.query("SELECT * FROM public.create_booking_atomic($1,60,NULL,'consultation','shared-resource',15)", [start]),
      db.query("SELECT * FROM public.create_booking_atomic($1,60,NULL,'consultation','shared-resource',15)", [start]),
    ]));
    assert.equal(results.filter(result => result.status === "fulfilled").length, 1);
    assert.equal(results.filter(result => result.status === "rejected").length, 1);
    const count = await db.query("SELECT count(*)::int AS n FROM public.bookings WHERE resource_key='shared-resource'");
    assert.equal(count.rows[0].n, 1);
  } finally { await db.close(); }
});
