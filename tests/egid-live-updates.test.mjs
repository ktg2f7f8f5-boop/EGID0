import assert from "node:assert/strict";
import { EventEmitter } from "node:events";
import Module, { createRequire } from "node:module";
import test from "node:test";

const require = createRequire(import.meta.url);
const path = require.resolve("../frappe_app/realtime/handlers.js");

// Loads a fresh copy of the handler with a fake Redis client and a clock that the test moves.
function load(t) {
  const redis = { subscribed: null, on() {}, connect: async () => {}, subscribe(channel, run) { this.subscribed = { channel, run }; } };
  const original = Module._load;
  Module._load = (name, ...rest) => name.endsWith("frappe/node_utils") ? { get_redis_subscriber: () => redis } : original(name, ...rest);
  t.after(() => { Module._load = original; });
  t.mock.timers.enable({ apis: ["setInterval"] });
  delete require.cache[path];
  return { handler: require(path), redis };
}

function socket(user, answer) {
  const one = new EventEmitter();
  const closed = [];
  Object.assign(one, { user, closed: 0, rooms: closed, disconnect() { this.closed += 1; }, frappe_request: async () => answer(),
    server: { of: (space) => ({ in: (room) => ({ disconnectSockets: (close) => closed.push([space, room, close]) }) }) } });
  return one;
}

const reply = (status, message) => () => ({ status, ok: status < 400, json: async () => ({ message }) });
const settle = () => new Promise((done) => setImmediate(done));

test("ending an account closes the connections of that account only, once per server", async (t) => {
  const { handler, redis } = load(t);
  const one = socket("a@example.test", reply(200, { user: "a@example.test" }));
  handler(one);
  await settle();
  assert.equal(redis.subscribed.channel, "egid_sessions_ended");
  redis.subscribed.run(JSON.stringify({ namespace: "egid.local", user: "a@example.test" }));
  for (const other of [JSON.stringify({ namespace: "egid.local" }), "null", "not json", "7"]) redis.subscribed.run(other);
  assert.deepEqual(one.rooms, [["/egid.local", "user:a@example.test", true]]);
});

test("an open connection is checked again and closes when the server no longer knows the account", async (t) => {
  const { handler } = load(t);
  const cases = [[reply(401), 1], [reply(403), 1], [reply(200, { user: "Guest" }), 1], [reply(200, { user: "a@example.test" }), 0],
    [reply(429), 0], [reply(502), 0], [() => { throw new Error("offline"); }, 0]];
  for (const [answer, closed] of cases) {
    const one = socket("a@example.test", answer);
    handler(one);
    t.mock.timers.tick(5 * 60 * 1000);
    await settle();
    assert.equal(one.closed, closed);
    one.emit("disconnect");
  }
});

test("a closed connection and a visitor are not checked", async (t) => {
  const { handler } = load(t);
  let asked = 0;
  const count = () => { asked += 1; return reply(401)(); };
  const gone = socket("a@example.test", count);
  handler(gone);
  gone.emit("disconnect");
  handler(socket("Guest", count));
  t.mock.timers.tick(20 * 60 * 1000);
  await settle();
  assert.equal(asked, 0);
});
