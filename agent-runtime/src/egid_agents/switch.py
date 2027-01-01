"""The one switch of the agents. It is off until EGID's own site says that it is on, and it goes off by itself when the site stops saying so.

The site holds the switch (EGID Agent Runtime Switch, egid_agent_runtime_enabled, off by default) and repeats its state every few minutes, with the agents that are
enabled there. Here that word counts for VALID_SECONDS only. No word, an old word, a storage that cannot be read: off.

Off means: no task is assigned, claimed, repeated or finished, and no model is asked. Nothing is lost by it: a task keeps its state, a retry keeps its turn, and an answer
that was already on its way is kept and used when the switch is on again. What cannot be taken back is a question that a model provider has already received.
"""
import json
import time
import uuid
from datetime import datetime, timezone

from egid_agents.registry import _connect

VALID_SECONDS = 900


class RuntimeStoppedError(RuntimeError):
    """The central switch is off, or the agent is not enabled on EGID's site."""


def initialize_switch():
    with _connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS runtime_switch (
            id INTEGER PRIMARY KEY CHECK(id=1),
            switch_id TEXT NOT NULL,
            enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
            agents_json TEXT NOT NULL DEFAULT '[]',
            changed_by TEXT NOT NULL,
            changed_at TEXT NOT NULL,
            valid_until INTEGER NOT NULL DEFAULT 0
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS runtime_switch_audit (
            event_id TEXT PRIMARY KEY,
            switch_id TEXT NOT NULL,
            event_type TEXT NOT NULL CHECK(event_type IN ('opened','closed','agents_changed','refused')),
            actor_id TEXT NOT NULL,
            reason TEXT NOT NULL,
            occurred_at TEXT NOT NULL
        )""")
        for change in ("UPDATE", "DELETE"):
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS runtime_switch_audit_no_{change.lower()}
                BEFORE {change} ON runtime_switch_audit
                BEGIN SELECT RAISE(ABORT, 'Switch events are append-only.'); END""")


def _note(db, switch_id, event_type, actor, reason):
    db.execute("INSERT INTO runtime_switch_audit VALUES(?,?,?,?,?,?)",
               (str(uuid.uuid4()), switch_id, event_type, actor, reason[:500], datetime.now(timezone.utc).isoformat()))


def read(db):
    """The state inside a transaction of the caller, so that a claim and the switch cannot pass each other."""
    row = db.execute("SELECT * FROM runtime_switch WHERE id=1").fetchone()
    on = bool(row and row["enabled"] == 1 and row["valid_until"] > int(time.time()))
    return {"open": on, "switch_id": row["switch_id"] if row else "", "agents": json.loads(row["agents_json"]) if on else [],
            "valid_until": row["valid_until"] if row else 0}


def current():
    initialize_switch()
    with _connect() as db:
        return read(db)


def may_run(agent_id=None):
    """What cannot be read is off."""
    try:
        state = current()
        return state["open"] and (agent_id is None or agent_id in state["agents"])
    except Exception:
        return False


def require_open(operation, actor, agent_id=None):
    if may_run(agent_id):
        return
    try:
        with _connect() as db:
            _note(db, read(db)["switch_id"], "refused", actor, f"{operation}{' ' + agent_id if agent_id else ''}")
    except Exception:
        pass  # a refusal that cannot be written down is still a refusal
    raise RuntimeStoppedError("The EGID agents are switched off.")


def set_switch(enabled, switch_id, agents, actor, reason, owners=()):
    """The word of the site. Everybody whom the site lets do it may close. Only a configured owner opens, and a switch that was closed is never opened again under its old number:
    a message that arrives late changes nothing."""
    actor, reason, switch_id = actor.strip(), reason.strip(), switch_id.strip()
    agents = sorted({str(agent).strip() for agent in agents or []} - {""})
    if not actor.startswith("human:") or len(actor) <= 6 or len(reason) < 3 or len(switch_id) < 8:
        raise ValueError("The switch needs its number, an authenticated person and a reason.")
    initialize_switch()
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        before = db.execute("SELECT * FROM runtime_switch WHERE id=1").fetchone()
        known = before is not None and before["switch_id"] == switch_id
        if enabled:
            if actor not in set(owners):
                raise PermissionError("Only a configured EGID owner may switch the agents on.")
            if db.execute("SELECT 1 FROM runtime_switch_audit WHERE switch_id=? AND event_type='closed'", (switch_id,)).fetchone():
                raise ValueError("This switch was closed. Switch the agents on again from EGID.")
            if not known and db.execute("SELECT 1 FROM runtime_switch_audit WHERE switch_id=? AND event_type='opened'", (switch_id,)).fetchone():
                raise ValueError("A newer switch has taken the place of this one.")
            if not known:
                _note(db, switch_id, "opened", actor, reason)
            elif json.loads(before["agents_json"]) != agents:
                _note(db, switch_id, "agents_changed", actor, ", ".join(agents) or "none")
        elif not known or before["enabled"]:
            _note(db, switch_id, "closed", actor, reason)
            if before is not None and before["enabled"] and not known:
                _note(db, before["switch_id"], "closed", actor, reason)
        now = datetime.now(timezone.utc).isoformat()
        db.execute("""INSERT INTO runtime_switch(id,switch_id,enabled,agents_json,changed_by,changed_at,valid_until) VALUES(1,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET switch_id=excluded.switch_id,enabled=excluded.enabled,agents_json=excluded.agents_json,
              changed_by=excluded.changed_by,changed_at=excluded.changed_at,valid_until=excluded.valid_until""",
                   (switch_id, int(bool(enabled)), json.dumps(agents), actor, now, int(time.time()) + VALID_SECONDS if enabled else 0))
        return read(db)
