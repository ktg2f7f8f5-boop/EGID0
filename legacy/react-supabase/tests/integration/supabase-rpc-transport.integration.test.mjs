import test from "node:test";
import assert from "node:assert/strict";
import { createClient } from "@supabase/supabase-js";

const SUPABASE_URL = "https://egid-integration.invalid";
const SUPABASE_KEY = "egid-public-test-key";

test("Supabase JS client sends the supervised assignment RPC with the exact server contract", async () => {
  let request;
  const fetchStub = async (input, init = {}) => {
    request = {
      url: new URL(typeof input === "string" ? input : input.url),
      method: init.method,
      headers: new Headers(init.headers),
      body: JSON.parse(init.body ?? "{}"),
    };
    return new Response(JSON.stringify([{
      id: "30000000-0000-4000-8000-000000000001",
      case_id: request.body.p_case_id,
      broker_user_id: request.body.p_broker_user_id,
      supervisor_user_id: request.body.p_supervisor_user_id,
      assigned_by: "00000000-0000-4000-8000-000000000001",
      assignment_reason: request.body.p_reason,
    }]), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  };

  const client = createClient(SUPABASE_URL, SUPABASE_KEY, {
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
    global: { fetch: fetchStub },
  });
  const payload = {
    p_case_id: "10000000-0000-4000-8000-000000000001",
    p_broker_user_id: "00000000-0000-4000-8000-000000000002",
    p_supervisor_user_id: "00000000-0000-4000-8000-000000000004",
    p_reason: "Integration test supervised assignment",
    p_expected_broker_user_id: null,
  };

  const { data, error } = await client.rpc("assign_brokerage_case", payload);
  assert.equal(error, null);
  assert.equal(request.method, "POST");
  assert.equal(request.url.pathname, "/rest/v1/rpc/assign_brokerage_case");
  assert.equal(request.headers.get("apikey"), SUPABASE_KEY);
  assert.deepEqual(request.body, payload);
  assert.equal(data[0].case_id, payload.p_case_id);
  assert.equal(data[0].supervisor_user_id, payload.p_supervisor_user_id);
});

test("Supabase JS client surfaces server-side assignment authorization failures", async () => {
  const fetchStub = async () => new Response(JSON.stringify({
    code: "42501",
    message: "Supervisor may only reassign cases under their current direct supervision",
    details: null,
    hint: null,
  }), {
    status: 403,
    headers: { "content-type": "application/json" },
  });
  const client = createClient(SUPABASE_URL, SUPABASE_KEY, {
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
    global: { fetch: fetchStub },
  });

  const { data, error } = await client.rpc("assign_brokerage_case", {
    p_case_id: "10000000-0000-4000-8000-000000000001",
    p_broker_user_id: "00000000-0000-4000-8000-000000000003",
    p_supervisor_user_id: "00000000-0000-4000-8000-000000000004",
    p_reason: "Out-of-scope reassignment attempt",
    p_expected_broker_user_id: "00000000-0000-4000-8000-000000000002",
  });
  assert.equal(data, null);
  assert.ok(error);
  assert.equal(error.code, "42501");
  assert.match(error.message, /current direct supervision/);
});
