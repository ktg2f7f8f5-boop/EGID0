/* Frappe loads this file in its live-updates server for every connection.
   Frappe asks who a connection belongs to only when it opens, so an open one outlives a stopped account.
   Here the server closes it: at once when EGID ends the sessions of an account, and after five minutes at the latest
   when the account was stopped some other way. */
const { get_redis_subscriber } = require("../../frappe/node_utils");

const CHANNEL = "egid_sessions_ended";
const RECHECK_MS = 5 * 60 * 1000;
let listening = false;

function listen(server) {
  if (listening) return;
  listening = true;
  const subscriber = get_redis_subscriber();
  subscriber.on("error", (error) => console.warn("egid live updates: redis error", error.message));
  subscriber.connect()
    .then(() => subscriber.subscribe(CHANNEL, (text) => {
      let ended = null;
      try { ended = JSON.parse(text); } catch (_error) { /* not from EGID */ }
      const { namespace, user } = ended || {};
      if (typeof namespace === "string" && typeof user === "string") server.of("/" + namespace).in("user:" + user).disconnectSockets(true);
    }))
    .catch((error) => { listening = false; console.warn("egid live updates: not listening", error.message); });
}

// A server that is busy or restarting proves nothing about the account, so only a clear answer closes the connection.
async function stillSameAccount(socket) {
  try {
    const answer = await socket.frappe_request("/api/method/egid_core.account_sessions.live_account");
    if (answer.status === 401 || answer.status === 403) return false;
    if (!answer.ok) return true;
    const { message } = await answer.json();
    return !message || !message.user || message.user === socket.user;
  } catch (_error) {
    return true;
  }
}

module.exports = function egidHandlers(socket) {
  listen(socket.server);
  if (!socket.user || socket.user === "Guest") return;
  const timer = setInterval(async () => {
    if (!(await stillSameAccount(socket))) socket.disconnect(true);
  }, RECHECK_MS);
  timer.unref();
  socket.on("disconnect", () => clearInterval(timer));
};
