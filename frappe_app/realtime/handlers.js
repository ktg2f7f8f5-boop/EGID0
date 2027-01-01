/* Frappe loads this file in its live-updates server for every connection.
   Frappe asks who a connection belongs to only when it opens, so an open one outlives a stopped account. Here it closes:
     - at once, when EGID ends the session (message over Redis);
     - right after it opens, when the account was stopped at that same moment;
     - within seconds, when the account was stopped in the database itself, which cannot send a message.
   The question is asked for all connections together, by session, so a session opened as another user counts too. */
const { createHash } = require("node:crypto");
const { get_redis_subscriber } = require("../../frappe/node_utils");
const { get_url } = require("../../frappe/realtime/utils");

const CHANNEL = "egid_sessions_ended";
const CHECK_PATH = "/api/method/egid_core.api.v1.live_sessions.ended";
const CHECK_MS = 2000;
// A server that is busy or restarting proves nothing about an account. After this long without an answer the connections
// close all the same: pages connect again by themselves, and then sign in is checked.
const SILENCE_MS = 60 * 1000;
const ANSWER_MS = 10 * 1000;
const MOST = 5000;

// Site -> its open connections. Our own list: the server drops a site's room when its last connection leaves, and one that
// opens at that moment stays behind in the dropped room, where neither a message nor a look at the room finds it.
const watched = new Map();
let listening = null;
let secrets = null;

const warn = (text, error) => console.warn("egid live updates: " + text, error.message);
const sessionOf = (socket) => (socket.sid && !socket.authorization_header ? createHash("sha256").update(socket.sid).digest("hex") : null);

function closeEnded(sockets, { sessions = [], accounts = [] }) {
  const [gone, stopped] = [new Set(sessions), new Set(accounts)];
  for (const socket of sockets) {
    if (gone.has(socket.egid_session) || (!socket.egid_session && stopped.has(socket.user))) socket.disconnect(true);
  }
}

function listen() {
  if (listening) return listening;
  const subscriber = get_redis_subscriber();
  subscriber.on("error", (error) => warn("redis error", error));
  // Messages are lost while Redis is away, so ask again when it is back.
  subscriber.on("ready", () => { for (const state of watched.values()) check(state); });
  listening = subscriber.connect()
    .then(() => subscriber.subscribe(CHANNEL, (text) => {
      let ended = null;
      try { ended = JSON.parse(text); } catch (_error) { /* not from EGID */ }
      const { namespace, user, sessions } = ended || {};
      const state = watched.get(namespace);
      if (!state) return;
      for (const socket of [...state.sockets]) if (socket.user === user) socket.disconnect(true);
      if (Array.isArray(sessions)) closeEnded([...state.sockets], { sessions });
    }))
    .catch((error) => { listening = null; warn("not listening", error); });
  return listening;
}

async function readSecret() {
  if (!secrets) {
    secrets = get_redis_subscriber();
    secrets.on("error", (error) => warn("redis error", error));
  }
  if (!secrets.isOpen) await secrets.connect();
  return secrets.get("socketio_auth_secret");
}

// A frozen Redis keeps the line open and never answers, so the wait needs an end of its own.
function secret() {
  let timer;
  const late = new Promise((_resolve, reject) => { timer = setTimeout(reject, ANSWER_MS, new Error("Redis does not answer")); timer.unref(); });
  return Promise.race([readSecret(), late]).finally(() => clearTimeout(timer));
}

// Runs by the clock and not at the end of a question, because a question can hang.
function closeUnanswered(state) {
  for (const socket of [...state.sockets]) if (Date.now() - socket.egid_since > SILENCE_MS) socket.disconnect(true);
}

async function ask(url, site, sockets) {
  const sessions = [...new Set(sockets.map((socket) => socket.egid_session).filter(Boolean))];
  const accounts = [...new Set(sockets.filter((socket) => !socket.egid_session).map((socket) => socket.user))];
  for (let from = 0; from < Math.max(sessions.length, accounts.length); from += MOST) {
    const answer = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Frappe-Site-Name": site, "X-Frappe-Socket-Secret": (await secret()) || "" },
      body: JSON.stringify({ sessions: sessions.slice(from, from + MOST), accounts: accounts.slice(from, from + MOST) }),
      signal: AbortSignal.timeout(ANSWER_MS),
    });
    if (!answer.ok) throw new Error("answer " + answer.status);
    const { message } = await answer.json();
    if (!message || !Array.isArray(message.sessions)) throw new Error("no clear answer");
    closeEnded(sockets, message);
  }
}

async function check(state) {
  if (state.busy) { state.again = true; return; }
  state.busy = true;
  try {
    do {
      state.again = false;
      // Every connection is asked about at the address it came through, so a false address answers for nobody else.
      const byUrl = new Map();
      for (const socket of state.sockets) {
        const url = get_url(socket, CHECK_PATH);
        byUrl.set(url, [...(byUrl.get(url) || []), socket]);
      }
      await Promise.all([...byUrl].map(async ([url, sockets]) => {
        const asked = Date.now();
        try {
          await ask(url, state.site, sockets);
          for (const socket of sockets) socket.egid_since = asked;
        } catch (error) {
          warn("could not check", error);
        }
      }));
    } while (state.again);
  } catch (error) {
    warn("could not check", error);
  } finally {
    state.busy = false;
  }
}

module.exports = async function egidHandlers(socket) {
  if (!socket.user || socket.user === "Guest") return;
  const site = socket.nsp.name.slice(1);
  socket.egid_session = sessionOf(socket);
  socket.egid_since = Date.now();
  let state = watched.get(site);
  if (!state) {
    state = { site, sockets: new Set(), busy: false, again: false };
    state.timer = setInterval(() => { closeUnanswered(state); check(state); }, CHECK_MS);
    state.timer.unref();
    watched.set(site, state);
  }
  state.sockets.add(socket);
  socket.on("disconnect", () => {
    state.sockets.delete(socket);
    if (state.sockets.size || watched.get(site) !== state) return;
    clearInterval(state.timer);
    watched.delete(site);
  });
  await listen(); // first hear about what ends from now on, then ask about what ended before
  await check(state);
};
