import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import vm from "node:vm";

const source = await readFile(
  new URL("../../frontend/egid-frappe-client.js", import.meta.url),
  "utf8",
);

function harness({ cookie = "csrf_token=csrf%2Btoken" } = {}) {
  const calls = [];
  const window = { location: { origin: "https://egid.example.test" } };
  const document = { cookie };
  const fetch = async (url, init) => {
    calls.push({ url: new URL(url), init });
    return new Response(JSON.stringify({ message: { ok: true, name: "ASSET-0001" } }), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  };
  vm.runInNewContext(source, {
    window, document, URL, AbortController, setTimeout, clearTimeout,
    fetch, JSON, Object, Number, String, TypeError, Error,
  });
  return { window, calls };
}

test("Frappe client uses same-origin session transport and exposes health/context reads", async () => {
  const { window, calls } = harness();
  assert.equal(calls.length, 0, "loading the adapter must not make network requests");
  const client = window.EGIDFrappeClient.create({ basePath: "/erp" });
  const health = await client.getHealth();
  const context = await client.getContext();

  assert.deepEqual(JSON.parse(JSON.stringify(health)), { ok: true, name: "ASSET-0001" });
  assert.deepEqual(JSON.parse(JSON.stringify(context)), { ok: true, name: "ASSET-0001" });
  assert.equal(calls.length, 2);
  assert.equal(calls[0].url.origin, window.location.origin);
  assert.equal(calls[0].url.pathname, "/erp/api/method/egid_core.api.v1.health.get_health");
  assert.equal(calls[0].init.method, "GET");
  assert.equal(calls[0].init.credentials, "same-origin");
  assert.equal(calls[1].url.pathname, "/erp/api/method/egid_core.api.v1.bootstrap.get_context");
});

test("Frappe write requests require and forward the CSRF cookie", async () => {
  const { window, calls } = harness();
  const client = window.EGIDFrappeClient.create({ basePath: "/erp" });
  const input = { asset_title: "Factory A", city: "10th of Ramadan" };
  const result = await client.submitIndustrialAsset(input);

  assert.equal(result.name, "ASSET-0001");
  assert.equal(calls.length, 1);
  assert.equal(calls[0].init.method, "POST");
  assert.equal(calls[0].init.credentials, "same-origin");
  assert.equal(calls[0].init.headers["X-Frappe-CSRF-Token"], "csrf+token");
  assert.deepEqual(JSON.parse(calls[0].init.body), input);
});

test("Frappe client rejects cross-origin base paths and blocks writes without CSRF", async () => {
  const { window, calls } = harness({ cookie: "" });
  assert.throws(
    () => window.EGIDFrappeClient.create({ basePath: "https://attacker.invalid/erp" }),
    /same-origin/,
  );
  const client = window.EGIDFrappeClient.create({ basePath: "/erp" });
  await assert.rejects(
    client.submitIndustrialAsset({ asset_title: "Factory B" }),
    /Missing Frappe CSRF token/,
  );
  assert.equal(calls.length, 0, "blocked writes must never reach fetch");
});
