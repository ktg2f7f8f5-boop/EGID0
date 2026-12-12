import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import vm from "node:vm";

const source = await readFile(new URL("../frontend/egid-frappe-client.js", import.meta.url), "utf8");

function loadClient(fetchImpl) {
  const window = { location: { origin: "https://egid.example" } };
  const context = {
    window,
    document: { cookie: "sid=test-session; csrf_token=test-csrf" },
    fetch: fetchImpl,
    URL,
    AbortController,
    setTimeout,
    clearTimeout,
    JSON,
    Object,
    String,
    Number,
    Math,
    Error
  };
  vm.runInNewContext(source, context, { filename: "egid-frappe-client.js" });
  return window.EGIDFrappeClient.create();
}

test("Frappe client rejects cross-origin base paths before making requests", () => {
  const window = { location: { origin: "https://egid.example" } };
  const context = { window, document: { cookie: "" }, URL, AbortController, setTimeout, clearTimeout, fetch: async () => { throw new Error("fetch must not run"); }, JSON, Object, String, Number, Math, Error };
  vm.runInNewContext(source, context, { filename: "egid-frappe-client.js" });
  assert.throws(() => window.EGIDFrappeClient.create({ basePath: "https://attacker.example/proxy" }), /same-origin path/);
  assert.throws(() => window.EGIDFrappeClient.create({ basePath: "//attacker.example/proxy" }), /same-origin path/);
  assert.throws(() => window.EGIDFrappeClient.create({ basePath: "/frappe?redirect=1" }), /same-origin path/);
});

test("Frappe client clamps invalid and excessive timeout values", async () => {
  let observedSignal;
  const window = { location: { origin: "https://egid.example" } };
  const context = {
    window, document: { cookie: "" }, URL, AbortController,
    setTimeout: (fn, ms) => { observedSignal = ms; return 1; },
    clearTimeout: () => {},
    fetch: async () => ({ ok: true, json: async () => ({ message: { status: "available" } }) }),
    JSON, Object, String, Number, Math, Error
  };
  vm.runInNewContext(source, context, { filename: "egid-frappe-client.js" });
  await window.EGIDFrappeClient.create({ timeoutMs: 999999 }).getHealth();
  assert.equal(observedSignal, 60000);
  await window.EGIDFrappeClient.create({ timeoutMs: "not-a-number" }).getHealth();
  assert.equal(observedSignal, 15000);
});

test("Frappe client supports a same-origin subpath base", async () => {
  let requestUrl;
  const window = { location: { origin: "https://egid.example" } };
  const context = { window, document: { cookie: "" }, URL, AbortController, setTimeout, clearTimeout, fetch: async (url) => { requestUrl = String(url); return { ok: true, json: async () => ({ message: { authenticated: false } }) }; }, JSON, Object, String, Number, Math, Error };
  vm.runInNewContext(source, context, { filename: "egid-frappe-client.js" });
  await window.EGIDFrappeClient.create({ basePath: "/frappe/" }).getContext();
  assert.equal(requestUrl, "https://egid.example/frappe/api/method/egid_core.api.v1.bootstrap.get_context");
});

test("Frappe client exposes a dedicated backend readiness check", async () => {
  let requestUrl;
  const client = loadClient(async (url) => {
    requestUrl = String(url);
    return { ok: true, json: async () => ({ message: { service: "egid-core", status: "available", database: "available", api_version: "v1" } }) };
  });
  const result = await client.getHealth();
  assert.equal(result.status, "available");
  assert.equal(result.database, "available");
  assert.ok(requestUrl.endsWith("/api/method/egid_core.api.v1.health.get_health"));
});

test("Frappe health check preserves backend-unavailable HTTP status", async () => {
  const client = loadClient(async () => ({
    ok: false,
    status: 503,
    json: async () => ({ message: { service: "egid-core", status: "unavailable", database: "unavailable" } })
  }));
  await assert.rejects(client.getHealth(), (error) => {
    assert.equal(error.status, 503);
    assert.equal(error.payload.message.status, "unavailable");
    return true;
  });
});

test("Frappe client uses same-origin credentials and unwraps Frappe message", async () => {
  let request;
  const client = loadClient(async (url, init) => {
    request = { url: String(url), init };
    return { ok: true, json: async () => ({ message: { authenticated: true } }) };
  });
  const result = await client.getContext();
  assert.equal(result.authenticated, true);
  assert.equal(request.init.credentials, "same-origin");
  assert.equal(new URL(request.url).origin, "https://egid.example");
  assert.equal(request.init.method, "GET");
});

test("Frappe writes include the CSRF header and never send session cookies manually", async () => {
  let request;
  const client = loadClient(async (_url, init) => {
    request = init;
    return { ok: true, json: async () => ({ message: { name: "EGID-AST-00001" } }) };
  });
  const result = await client.submitIndustrialAsset({ asset_title: "Factory", city: "Badr" });
  assert.equal(result.name, "EGID-AST-00001");
  assert.equal(request.method, "POST");
  assert.equal(request.credentials, "same-origin");
  assert.equal(request.headers["X-Frappe-CSRF-Token"], "test-csrf");
  assert.equal(Object.keys(request.headers).some((key) => key.toLowerCase() === "cookie"), false);
});



test("Frappe writes fail closed when the CSRF cookie is missing", async () => {
  let fetchCalled = false;
  const window = { location: { origin: "https://egid.example" } };
  const context = {
    window,
    document: { cookie: "sid=test-session" },
    fetch: async () => { fetchCalled = true; throw new Error("fetch must not run"); },
    URL, AbortController, setTimeout, clearTimeout, JSON, Object, String, Number, Math, Error
  };
  vm.runInNewContext(source, context, { filename: "egid-frappe-client.js" });
  const client = window.EGIDFrappeClient.create();
  await assert.rejects(client.submitIndustrialAsset({ asset_title: "Factory" }), /Missing Frappe CSRF token/);
  assert.equal(fetchCalled, false);
});

test("Frappe writes fail closed when the CSRF cookie contains malformed encoding", async () => {
  let fetchCalled = false;
  const window = { location: { origin: "https://egid.example" } };
  const context = {
    window,
    document: { cookie: "sid=test-session; csrf_token=%E0%A4%A" },
    fetch: async () => { fetchCalled = true; throw new Error("fetch must not run"); },
    URL, AbortController, setTimeout, clearTimeout, JSON, Object, String, Number, Math, Error
  };
  vm.runInNewContext(source, context, { filename: "egid-frappe-client.js" });
  const client = window.EGIDFrappeClient.create();
  await assert.rejects(client.submitIndustrialAsset({ asset_title: "Factory" }), /invalid CSRF cookie/);
  assert.equal(fetchCalled, false);
});

test("Frappe client rejects successful non-JSON responses instead of treating them as success", async () => {
  const client = loadClient(async () => ({ ok: true, json: async () => { throw new SyntaxError("Unexpected token"); } }));
  await assert.rejects(client.getContext(), /non-JSON response/);
});

test("Frappe client surfaces HTTP failures with status and payload", async () => {
  const client = loadClient(async () => ({
    ok: false,
    status: 403,
    json: async () => ({ exception: "frappe.PermissionError" })
  }));
  await assert.rejects(client.publishAsset({ asset: "EGID-AST-00001" }), (error) => {
    assert.equal(error.status, 403);
    assert.equal(error.payload.exception, "frappe.PermissionError");
    return true;
  });
});

test("Frappe client exposes role-gated review and inquiry workflow endpoints", async () => {
  const calls = [];
  const client = loadClient(async (url, init) => {
    calls.push({ url: String(url), init });
    return { ok: true, json: async () => ({ message: { ok: true } }) };
  });
  await client.listReviewQueue({ verification_status: "Pending Review", page_length: 10 });
  await client.listInquiries({ status: "New" });
  await client.updateInquiry({ inquiry: "EGID-INQ-00001", status: "Under Review" });
  assert.ok(calls[0].url.includes("assets.list_review_queue"));
  assert.equal(new URL(calls[0].url).searchParams.get("verification_status"), "Pending Review");
  assert.ok(calls[1].url.includes("assets.list_inquiries"));
  assert.ok(calls[2].url.includes("assets.update_inquiry"));
  assert.equal(calls[2].init.method, "POST");
  assert.equal(calls[2].init.credentials, "same-origin");
});

const html = await readFile(new URL("../index.html", import.meta.url), "utf8");

test("EGID shell loads the Frappe adapter and shows truthful backend readiness states", () => {
  assert.match(html, /<script src="frontend\/egid-frappe-client\.js"><\/script>/);
  assert.match(html, /id="egidBackendStatus"/);
  assert.match(html, /data-state="unconfigured"/);
  assert.match(html, /window\.EGID_API_BASE/);
  assert.match(html, /result\.status === "available" && result\.database === "available"/);
  assert.match(html, /setState\("offline"\)/);
  assert.match(html, /setInterval\(check, 60000\)/);
});


test("Frappe client exposes human-supervised AI operations endpoints", async () => {
  const calls = [];
  const client = loadClient(async (url, init) => {
    calls.push({ url: String(url), init });
    return { ok: true, json: async () => ({ message: { ok: true } }) };
  });
  await client.getAgentSupervision();
  await client.getHumanReviewQueue({ limit: 25 });
  await client.assignAgentManager({ agent_id: "seo_intelligence", manager_user: "manager@example.com", scope: "SEO review", reason: "Assign owner" });
  await client.reviewAgentTask({ task_id: "task-123", decision: "confirm", reason: "Evidence verified" });
  assert.ok(calls[0].url.includes("ai_operations.list_agent_supervision"));
  assert.ok(calls[1].url.includes("ai_operations.list_human_review_queue"));
  assert.equal(new URL(calls[1].url).searchParams.get("limit"), "25");
  assert.ok(calls[2].url.includes("ai_operations.assign_agent_manager"));
  assert.equal(calls[2].init.method, "POST");
  assert.ok(calls[3].url.includes("ai_operations.review_agent_task"));
  assert.equal(calls[3].init.method, "POST");
  assert.equal(calls[3].init.headers["X-Frappe-CSRF-Token"], "test-csrf");
});
