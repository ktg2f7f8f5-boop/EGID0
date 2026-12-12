import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import vm from "node:vm";

const source = await readFile(
  new URL("../../frontend/egid-frappe-client.js", import.meta.url),
  "utf8",
);

function createHarness() {
  const calls = [];
  const responses = [
    { name: "ASSET-0007", verification_status: "Pending Review", publication_status: "Unpublished" },
    { name: "ASSET-0007", verification_status: "Verified" },
    { name: "ASSET-0007", publication_status: "Published" },
    { name: "INQUIRY-0004", status: "New" },
    { name: "INQUIRY-0004", status: "Under Review", assigned_to: "broker@example.test" },
  ];
  const window = { location: { origin: "https://egid.example.test" } };
  const document = { cookie: "sid=session-cookie; csrf_token=csrf%2Btoken" };
  const fetch = async (url, init) => {
    calls.push({ url: new URL(url), init });
    const payload = responses.shift();
    return new Response(JSON.stringify({ message: payload }), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  };
  vm.runInNewContext(source, {
    window, document, URL, AbortController, setTimeout, clearTimeout,
    fetch, JSON, Object, Number, String, TypeError, Error,
  });
  return { client: window.EGIDFrappeClient.create({ basePath: "/erp" }), calls };
}

test("industrial brokerage operational journey uses authenticated Frappe endpoints in controlled order", async () => {
  const { client, calls } = createHarness();

  const submitted = await client.submitIndustrialAsset({
    asset_title: "Industrial facility",
    asset_type: "Factory",
    city: "10th of Ramadan",
    area_sqm: 2400,
  });
  const reviewed = await client.reviewAsset({
    asset: submitted.name,
    decision: "Verified",
    notes: "Ownership and technical documents reviewed",
  });
  const published = await client.publishAsset({ asset: reviewed.name });
  const inquiry = await client.submitAssetInquiry({
    asset: published.name,
    subject: "Factory viewing request",
    contact_name: "Test client",
    contact_phone: "01000000000",
    message: "Please arrange an official viewing",
  });
  const updated = await client.updateInquiry({
    inquiry: inquiry.name,
    status: "Under Review",
    assigned_to: "broker@example.test",
  });

  assert.equal(updated.status, "Under Review");
  assert.equal(updated.assigned_to, "broker@example.test");
  assert.deepEqual(calls.map(({ url, init }) => [url.pathname, init.method]), [
    ["/erp/api/method/egid_core.api.v1.assets.submit_asset", "POST"],
    ["/erp/api/method/egid_core.api.v1.assets.review_asset", "POST"],
    ["/erp/api/method/egid_core.api.v1.assets.publish_asset", "POST"],
    ["/erp/api/method/egid_core.api.v1.assets.submit_inquiry", "POST"],
    ["/erp/api/method/egid_core.api.v1.assets.update_inquiry", "POST"],
  ]);
  for (const { url, init } of calls) {
    assert.equal(url.origin, "https://egid.example.test");
    assert.equal(init.credentials, "same-origin");
    assert.equal(init.headers["X-Frappe-CSRF-Token"], "csrf+token");
  }
  assert.deepEqual(JSON.parse(calls[0].init.body), {
    asset_title: "Industrial facility",
    asset_type: "Factory",
    city: "10th of Ramadan",
    area_sqm: 2400,
  });
  assert.deepEqual(JSON.parse(calls[1].init.body), {
    asset: "ASSET-0007",
    decision: "Verified",
    notes: "Ownership and technical documents reviewed",
  });
  assert.deepEqual(JSON.parse(calls[2].init.body), { asset: "ASSET-0007" });
  assert.deepEqual(JSON.parse(calls[3].init.body), {
    asset: "ASSET-0007",
    subject: "Factory viewing request",
    contact_name: "Test client",
    contact_phone: "01000000000",
    message: "Please arrange an official viewing",
  });
  assert.deepEqual(JSON.parse(calls[4].init.body), {
    inquiry: "INQUIRY-0004",
    status: "Under Review",
    assigned_to: "broker@example.test",
  });
});

test("brokerage writes stop immediately when the Frappe CSRF cookie is absent", async () => {
  const calls = [];
  const window = { location: { origin: "https://egid.example.test" } };
  const document = { cookie: "sid=session-cookie" };
  const fetch = async (...args) => { calls.push(args); throw new Error("fetch must not be called"); };
  vm.runInNewContext(source, {
    window, document, URL, AbortController, setTimeout, clearTimeout,
    fetch, JSON, Object, Number, String, TypeError, Error,
  });
  const client = window.EGIDFrappeClient.create({ basePath: "/erp" });
  await assert.rejects(
    client.submitIndustrialAsset({ asset_title: "Blocked", city: "Badr", asset_type: "Factory" }),
    /Missing Frappe CSRF token/,
  );
  assert.equal(calls.length, 0);
});


test("Frappe client rejects cross-origin base paths before any network request", () => {
  const calls = [];
  const window = { location: { origin: "https://egid.example.test" } };
  const document = { cookie: "sid=session-cookie; csrf_token=csrf-token" };
  const fetch = async (...args) => { calls.push(args); };
  vm.runInNewContext(source, {
    window, document, URL, AbortController, setTimeout, clearTimeout,
    fetch, JSON, Object, Number, String, TypeError, Error,
  });
  assert.throws(
    () => window.EGIDFrappeClient.create({ basePath: "https://attacker.example/erp" }),
    /same-origin path/,
  );
  assert.equal(calls.length, 0);
});

test("malformed CSRF cookie encoding fails closed for brokerage writes", async () => {
  const calls = [];
  const window = { location: { origin: "https://egid.example.test" } };
  const document = { cookie: "sid=session-cookie; csrf_token=%E0%A4%A" };
  const fetch = async (...args) => { calls.push(args); };
  vm.runInNewContext(source, {
    window, document, URL, AbortController, setTimeout, clearTimeout,
    fetch, JSON, Object, Number, String, TypeError, Error,
  });
  const client = window.EGIDFrappeClient.create({ basePath: "/erp" });
  await assert.rejects(
    client.submitIndustrialAsset({ asset_title: "Blocked", city: "Badr", asset_type: "Factory" }),
    /Missing Frappe CSRF token/,
  );
  assert.equal(calls.length, 0);
});

test("brokerage client preserves HTTP status and structured Frappe error payload", async () => {
  const calls = [];
  const window = { location: { origin: "https://egid.example.test" } };
  const document = { cookie: "sid=session-cookie; csrf_token=csrf-token" };
  const fetch = async (url, init) => {
    calls.push({ url: new URL(url), init });
    return new Response(JSON.stringify({
      exception: "frappe.PermissionError",
      message: "Not permitted to review this asset",
    }), { status: 403, headers: { "content-type": "application/json" } });
  };
  vm.runInNewContext(source, {
    window, document, URL, AbortController, setTimeout, clearTimeout,
    fetch, JSON, Object, Number, String, TypeError, Error,
  });
  const client = window.EGIDFrappeClient.create({ basePath: "/erp" });
  await assert.rejects(client.reviewAsset({ asset: "ASSET-1", decision: "Verified" }), (error) => {
    assert.equal(error.status, 403);
    assert.equal(error.message, "frappe.PermissionError");
    assert.equal(error.payload.message, "Not permitted to review this asset");
    return true;
  });
  assert.equal(calls.length, 1);
});

test("brokerage read filters are URL-encoded and remain same-origin", async () => {
  const calls = [];
  const window = { location: { origin: "https://egid.example.test" } };
  const document = { cookie: "sid=session-cookie" };
  const fetch = async (url, init) => {
    calls.push({ url: new URL(url), init });
    return new Response(JSON.stringify({ message: { items: [] } }), {
      status: 200, headers: { "content-type": "application/json" },
    });
  };
  vm.runInNewContext(source, {
    window, document, URL, AbortController, setTimeout, clearTimeout,
    fetch, JSON, Object, Number, String, TypeError, Error,
  });
  const client = window.EGIDFrappeClient.create({ basePath: "/erp" });
  await client.listPublishedAssets({ city: "10th of Ramadan", asset_type: "Industrial Land" });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url.origin, "https://egid.example.test");
  assert.equal(calls[0].url.searchParams.get("city"), "10th of Ramadan");
  assert.equal(calls[0].url.searchParams.get("asset_type"), "Industrial Land");
  assert.equal(calls[0].init.method, "GET");
  assert.equal(calls[0].init.credentials, "same-origin");
});
