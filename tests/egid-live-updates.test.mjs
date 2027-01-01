import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { EventEmitter } from "node:events";
import Module, { createRequire } from "node:module";
import test from "node:test";

const require = createRequire(import.meta.url);
const path = require.resolve("../frappe_app/realtime/handlers.js");
const hash = (sid) => createHash("sha256").update(sid).digest("hex");
const settle = async () => { for (let turn = 0; turn < 20; turn += 1) await new Promise((done) => setImmediate(done)); };

// Loads a fresh copy of the handler with a fake Redis, a clock that the test moves, and a server that answers what the test says.
function load(t, answer) {
  const redis = { events: {}, isOpen: true, on(name, run) { this.events[name] = run; }, connect: async () => {}, get: async () => "secret",
    subscribe: async (channel, run) => { redis.channel = channel; redis.send = (message) => run(typeof message === "string" ? message : JSON.stringify(message)); } };
  const asked = [];
  const [original, fetch] = [Module._load, globalThis.fetch];
  Module._load = (name, ...rest) => {
    if (name.endsWith("frappe/node_utils")) return { get_redis_subscriber: () => redis };
    if (name.endsWith("frappe/realtime/utils")) return { get_url: (socket, to) => socket.origin + to };
    return original(name, ...rest);
  };
  globalThis.fetch = async (url, options) => { asked.push({ url, headers: options.headers, ...JSON.parse(options.body) }); return answer(asked.at(-1)); };
  t.after(() => { Module._load = original; globalThis.fetch = fetch; });
  t.mock.method(console, "warn", () => {});
  t.mock.timers.enable({ apis: ["setInterval", "Date"] });
  delete require.cache[path];
  const handler = require(path);
  const open = (user, sid, more = {}) => {
    const one = Object.assign(new EventEmitter(), { user, sid, closed: 0, origin: "https://egid.test", nsp: { name: "/egid.local" } }, more);
    one.disconnect = () => { one.closed += 1; one.emit("disconnect"); };
    handler(one);
    return one;
  };
  return { redis, asked, open };
}

const reply = (sessions = [], accounts = []) => ({ ok: true, status: 200, json: async () => ({ message: { sessions, accounts } }) });

test("a message closes the account's connections and the ones opened from it as another user, and no others", async (t) => {
  const { redis, open } = load(t, () => reply());
  const [mine, borrowed, own, elsewhere] = [open("a@x.test", "s1"), open("b@x.test", "s2"), open("b@x.test", "s3"), open("a@x.test", "s1", { nsp: { name: "/other.site" } })];
  await settle();
  assert.equal(redis.channel, "egid_sessions_ended");
  for (const other of ["null", "not json", "7", { namespace: "egid.local" }, { user: "a@x.test" }]) redis.send(other);
  assert.equal(mine.closed, 0);
  redis.send({ namespace: "egid.local", user: "a@x.test", sessions: [hash("s1"), hash("s2")] });
  assert.deepEqual([mine.closed, borrowed.closed, own.closed, elsewhere.closed], [1, 1, 0, 0]);
});

test("an account stopped at the moment its connection opens is noticed at once, without waiting for the clock", async (t) => {
  const { open } = load(t, () => reply([hash("s1")]));
  const one = open("a@x.test", "s1");
  await settle();
  assert.equal(one.closed, 1);
});

test("an account stopped in the database is noticed at the next question, within two seconds", async (t) => {
  let ended = [];
  const { asked, open } = load(t, () => reply(ended));
  const [one, other] = [open("a@x.test", "s1"), open("b@x.test", "s2")];
  await settle();
  ended = [hash("s1")];
  t.mock.timers.tick(2000);
  await settle();
  assert.deepEqual([one.closed, other.closed], [1, 0]);
  assert.equal(asked.at(-1).headers["X-Frappe-Socket-Secret"], "secret");
  assert.ok(!JSON.stringify(asked).includes('"s1"'), "the usable session id never leaves the server");
});

test("a connection that opens while a question is on its way is asked about too", async (t) => {
  let release;
  const { asked, open } = load(t, (question) => question.sessions.includes(hash("late")) ? reply([hash("late")]) : new Promise((done) => { release = () => done(reply()); }));
  open("a@x.test", "s1");
  await settle();
  const late = open("b@x.test", "late");
  await settle();
  assert.equal(asked.length, 1);
  release();
  await settle();
  assert.equal(late.closed, 1);
});

test("a connection by token is judged by its account", async (t) => {
  const { open } = load(t, () => reply([], ["a@x.test"]));
  const [token, cookie] = [open("a@x.test", undefined, { authorization_header: "Bearer x" }), open("a@x.test", "s1")];
  await settle();
  assert.deepEqual([token.closed, cookie.closed], [1, 0]);
});

test("a busy server closes nothing, a server that stays silent for a minute closes all", async (t) => {
  for (const broken of [() => ({ ok: false, status: 502 }), () => ({ ok: true, json: async () => ({}) }), () => { throw new Error("offline"); }]) {
    await t.test(String(broken), async (inner) => {
      const { open } = load(inner, broken);
      const one = open("a@x.test", "s1");
      await settle();
      for (let at = 0; at < 60; at += 2) { inner.mock.timers.tick(2000); await settle(); }
      assert.equal(one.closed, 0);
      inner.mock.timers.tick(2000);
      await settle();
      assert.equal(one.closed, 1);
    });
  }
});

test("a Redis or a server that hangs without a word closes nothing for a minute, and then all", async (t) => {
  for (const hanging of ["get", "connect", "server"]) {
    await t.test(hanging, async (inner) => {
      const never = () => new Promise(() => {});
      const { open, redis } = load(inner, hanging === "server" ? never : () => reply());
      if (hanging !== "server") redis[hanging] = never;
      if (hanging === "connect") redis.isOpen = false;
      const one = open("a@x.test", "s1");
      await settle();
      for (let at = 0; at < 60; at += 2) { inner.mock.timers.tick(2000); await settle(); }
      assert.equal(one.closed, 0);
      inner.mock.timers.tick(2000);
      await settle();
      assert.equal(one.closed, 1);
    });
  }
});

test("a false address answers only for the connection that gave it", async (t) => {
  const { open } = load(t, ({ url }) => reply(url.startsWith("https://egid.test/") ? [hash("s1")] : []));
  const [one] = [open("a@x.test", "s1"), open("x@x.test", "s9", { origin: "https://false.test" })];
  await settle();
  assert.equal(one.closed, 1);
});

test("a visitor and a closed connection are not asked about, and Redis coming back asks again", async (t) => {
  const { asked, open, redis } = load(t, () => reply());
  open("Guest", "g");
  await settle();
  assert.equal(asked.length, 0);
  const one = open("a@x.test", "s1");
  await settle();
  redis.events.ready();
  await settle();
  assert.equal(asked.length, 2);
  one.emit("disconnect");
  t.mock.timers.tick(20 * 60 * 1000);
  await settle();
  assert.equal(asked.length, 2);
});
