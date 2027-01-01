"""Durable, lease-based advisory task worker.

The worker only processes explicitly assigned Active agents. It uses the existing
four-provider advisory review engine; it has no write-capable tools or external actions.
Human review remains mandatory after every successful result.
"""
import json
import os
import re
import socket
import threading
import time
import uuid
from datetime import datetime, timezone

from egid_agents.registry import _connect, list_agents
from egid_agents.delegation import initialize_delegation, update_task_status, get_task
from egid_agents.crew import run_four_model_review, provider_readiness
from egid_agents.agent_profiles import get_agent_profile
from egid_agents import switch

LEASE_SECONDS = max(60, int(os.getenv("EGID_WORKER_LEASE_SECONDS", "300")))
HEARTBEAT_SECONDS = max(10, min(LEASE_SECONDS // 3, int(os.getenv("EGID_WORKER_HEARTBEAT_SECONDS", "30"))))
MAX_ATTEMPTS = max(1, min(10, int(os.getenv("EGID_WORKER_MAX_ATTEMPTS", "3"))))
CIRCUIT_FAILURE_THRESHOLD = max(2, min(20, int(os.getenv("EGID_WORKER_CIRCUIT_FAILURE_THRESHOLD", "5"))))
CIRCUIT_COOLDOWN_SECONDS = max(60, min(3600, int(os.getenv("EGID_WORKER_CIRCUIT_COOLDOWN_SECONDS", "300"))))
HEARTBEAT_STALE_SECONDS = max(90, HEARTBEAT_SECONDS * 3)


class SensitiveTaskContextError(ValueError):
    """Raised when task context appears to contain data prohibited from model submission."""


class ProviderPoolUnavailableError(RuntimeError):
    """Raised when no configured advisory model provider completes a task."""


SENSITIVE_PATTERNS = [
    re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE),
    re.compile(r"(?<!\d)(?:\+?20|0020)?\s?0?1[0125]\d{8}(?!\d)"),
    re.compile(r"(?<!\d)\d{14}(?!\d)"),
    re.compile(r"(?<!\d)EG\d{27}(?![A-Z0-9])", re.IGNORECASE),
    re.compile(r"(?i)(api[_ -]?key|password|passwd|secret|bearer)\s*[:=]\s*\S+"),
]


def validate_task_context(task):
    content = (str(task.get("title") or "") + "\n" + str(task.get("description") or ""))
    for pattern in SENSITIVE_PATTERNS:
        if pattern.search(content):
            raise SensitiveTaskContextError(
                "Task context appears to contain personal contact, identity, banking, or secret data. "
                "Redact it and create a new sanitized task; the content was not sent to model providers."
            )


WORKER_ID = os.getenv("EGID_WORKER_ID", f"{socket.gethostname()}:{uuid.uuid4()}")


def _now_epoch():
    return int(time.time())


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def initialize_worker():
    initialize_delegation()
    switch.initialize_switch()
    with _connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS worker_task_leases (
            task_id TEXT PRIMARY KEY REFERENCES delegated_tasks(task_id),
            worker_id TEXT NOT NULL,
            lease_token TEXT NOT NULL,
            lease_expires_at INTEGER NOT NULL,
            heartbeat_at TEXT NOT NULL,
            attempt_count INTEGER NOT NULL DEFAULT 0,
            retry_count INTEGER NOT NULL DEFAULT 0,
            next_attempt_at INTEGER NOT NULL DEFAULT 0,
            state TEXT NOT NULL CHECK(state IN ('leased','completed','retry','dead_letter')),
            last_error TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""")
        columns = {row[1] for row in db.execute("PRAGMA table_info(worker_task_leases)").fetchall()}
        if "retry_count" not in columns:
            db.execute("ALTER TABLE worker_task_leases ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0")
            db.execute("UPDATE worker_task_leases SET retry_count=attempt_count WHERE attempt_count>0")
        if "next_attempt_at" not in columns:
            db.execute("ALTER TABLE worker_task_leases ADD COLUMN next_attempt_at INTEGER NOT NULL DEFAULT 0")
        if "held_attempt" not in columns:
            db.execute("ALTER TABLE worker_task_leases ADD COLUMN held_attempt INTEGER NOT NULL DEFAULT 0")
        db.execute("CREATE INDEX IF NOT EXISTS idx_worker_lease_expiry ON worker_task_leases(state,lease_expires_at,next_attempt_at)")
        db.execute("""CREATE TABLE IF NOT EXISTS worker_execution_results (
            task_id TEXT NOT NULL REFERENCES delegated_tasks(task_id),
            attempt INTEGER NOT NULL,
            worker_id TEXT NOT NULL,
            result_json TEXT NOT NULL,
            result_sha256 TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY(task_id,attempt)
        )""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS prevent_worker_result_update
            BEFORE UPDATE ON worker_execution_results
            BEGIN SELECT RAISE(ABORT, 'worker execution evidence is append-only'); END""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS prevent_worker_result_delete
            BEFORE DELETE ON worker_execution_results
            BEGIN SELECT RAISE(ABORT, 'worker execution evidence is append-only'); END""")
        db.execute("""CREATE TABLE IF NOT EXISTS worker_circuit_breakers (
            circuit_id TEXT PRIMARY KEY,
            state TEXT NOT NULL CHECK(state IN ('closed','open','half_open')),
            failure_count INTEGER NOT NULL DEFAULT 0,
            opened_at INTEGER,
            open_until INTEGER,
            last_error TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        )""")
        db.execute("""INSERT OR IGNORE INTO worker_circuit_breakers
            (circuit_id,state,failure_count,updated_at)
            VALUES('advisory_provider_pool','closed',0,?)""", (_now_iso(),))
        db.execute("""CREATE TABLE IF NOT EXISTS worker_heartbeats (
            worker_id TEXT PRIMARY KEY,
            started_at TEXT NOT NULL,
            heartbeat_at TEXT NOT NULL,
            state TEXT NOT NULL,
            current_task_id TEXT,
            completed_count INTEGER NOT NULL DEFAULT 0,
            failed_count INTEGER NOT NULL DEFAULT 0
        )""")


def worker_status():
    initialize_worker()
    now = _now_epoch()
    with _connect() as db:
        circuit = db.execute("SELECT * FROM worker_circuit_breakers WHERE circuit_id='advisory_provider_pool'").fetchone()
        rows = db.execute("""SELECT worker_id,started_at,heartbeat_at,state,current_task_id,
            completed_count,failed_count FROM worker_heartbeats ORDER BY worker_id""").fetchall()
        leases = db.execute("""SELECT state,COUNT(*) AS count FROM worker_task_leases
            GROUP BY state""").fetchall()
        runtime_switch = switch.read(db)
    workers = []
    for row in rows:
        item = dict(row)
        try:
            heartbeat = datetime.fromisoformat(item["heartbeat_at"]).timestamp()
        except (TypeError, ValueError):
            heartbeat = 0
        item["healthy"] = now - int(heartbeat) <= HEARTBEAT_STALE_SECONDS
        workers.append(item)
    return {
        "worker_enabled": os.getenv("EGID_WORKER_ENABLED", "false").lower() == "true",
        "runtime_switch": {"open": runtime_switch["open"], "valid_until": runtime_switch["valid_until"],
                           "enabled_agents": len(runtime_switch["agents"])},
        "worker_processes": workers,
        "lease_counts": {row["state"]: row["count"] for row in leases},
        "lease_seconds": LEASE_SECONDS,
        "heartbeat_seconds": HEARTBEAT_SECONDS,
        "heartbeat_stale_after_seconds": HEARTBEAT_STALE_SECONDS,
        "max_attempts": MAX_ATTEMPTS,
        "circuit_breaker": dict(circuit) if circuit else {"state": "not_verified"},
        "execution_backend": "four_provider_advisory_review",
        "configured_provider_count": sum(1 for item in provider_readiness().values() if item["configured"]),
        "human_review_required": True,
        "external_actions_enabled": False,
    }


def heartbeat(worker_id=WORKER_ID, state="idle", current_task_id=None):
    initialize_worker()
    now = _now_iso()
    with _connect() as db:
        db.execute("""INSERT INTO worker_heartbeats
            (worker_id,started_at,heartbeat_at,state,current_task_id)
            VALUES(?,?,?,?,?)
            ON CONFLICT(worker_id) DO UPDATE SET heartbeat_at=excluded.heartbeat_at,
                state=excluded.state,current_task_id=excluded.current_task_id""",
            (worker_id, now, now, state, current_task_id))


def _circuit_allows_claim(db, now):
    row = db.execute("SELECT * FROM worker_circuit_breakers WHERE circuit_id='advisory_provider_pool'").fetchone()
    if not row:
        return True
    if row["state"] == "open":
        if row["open_until"] and row["open_until"] > now:
            return False
        db.execute("""UPDATE worker_circuit_breakers SET state='half_open',updated_at=?
            WHERE circuit_id='advisory_provider_pool'""", (_now_iso(),))
    current = db.execute("SELECT state FROM worker_circuit_breakers WHERE circuit_id='advisory_provider_pool'").fetchone()
    if current and current["state"] == "half_open":
        active = db.execute("""SELECT COUNT(*) AS n FROM worker_task_leases
            WHERE state='leased' AND lease_expires_at>?""", (now,)).fetchone()["n"]
        if active:
            return False
    return True


def _record_circuit_success():
    initialize_worker()
    with _connect() as db:
        db.execute("""UPDATE worker_circuit_breakers SET state='closed',failure_count=0,
            opened_at=NULL,open_until=NULL,last_error='',updated_at=?
            WHERE circuit_id='advisory_provider_pool'""", (_now_iso(),))


def _record_circuit_failure(error):
    initialize_worker()
    now = _now_epoch()
    message = f"{type(error).__name__}: {str(error)[:400]}"
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM worker_circuit_breakers WHERE circuit_id='advisory_provider_pool'").fetchone()
        count = (row["failure_count"] if row else 0) + 1
        should_open = count >= CIRCUIT_FAILURE_THRESHOLD or (row and row["state"] == "half_open")
        db.execute("""UPDATE worker_circuit_breakers SET state=?,failure_count=?,
            opened_at=CASE WHEN ? THEN ? ELSE opened_at END,
            open_until=CASE WHEN ? THEN ? ELSE open_until END,
            last_error=?,updated_at=? WHERE circuit_id='advisory_provider_pool'""",
            ("open" if should_open else "closed", count, int(should_open), now,
             int(should_open), now + CIRCUIT_COOLDOWN_SECONDS, message, _now_iso()))


def claim_task(worker_id=WORKER_ID):
    """Atomically claim one assigned task or reclaim an expired lease."""
    initialize_worker()
    now = _now_epoch()
    token = str(uuid.uuid4())
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if not any(item["configured"] for item in provider_readiness().values()):
            return None
        # While the switch is off nothing is taken, repeated or given up. The tasks of an agent that is not enabled wait in the same way.
        enabled = switch.read(db)["agents"]
        if not enabled or not _circuit_allows_claim(db, now):
            return None
        these = ",".join("?" * len(enabled))
        expired = db.execute(f"""SELECT l.task_id,l.attempt_count,l.retry_count,l.held_attempt,t.status,t.assigned_agent_id,l.state
            FROM worker_task_leases l JOIN delegated_tasks t USING(task_id)
            WHERE ((l.state='retry' AND l.next_attempt_at <= ?) OR (l.state='leased' AND l.lease_expires_at < ?))
            AND t.assigned_agent_id IN ({these})
            ORDER BY l.updated_at LIMIT 1""", (now, now, *enabled)).fetchone()
        if expired:
            if expired["status"] in {"completed", "failed", "needs_human_review"}:
                db.execute("UPDATE worker_task_leases SET state='completed',updated_at=? WHERE task_id=?",
                           (_now_iso(), expired["task_id"]))
                return None
            if expired["retry_count"] >= MAX_ATTEMPTS:
                db.execute("""UPDATE worker_task_leases SET state='dead_letter',
                    last_error='Lease expired; retry limit reached',updated_at=?
                    WHERE task_id=?""", (_now_iso(), expired["task_id"]))
                task_to_fail = (expired["task_id"], expired["status"], expired["assigned_agent_id"])
            else:
                db.execute("""UPDATE worker_task_leases SET worker_id=?,lease_token=?,
                    lease_expires_at=?,heartbeat_at=?,attempt_count=attempt_count+1,
                    retry_count=retry_count+1,next_attempt_at=0,
                    state='leased',last_error='Previous lease expired or retry delay elapsed',updated_at=?
                    WHERE task_id=?""",
                    (worker_id, token, now + LEASE_SECONDS, _now_iso(), _now_iso(), expired["task_id"]))
                task = db.execute("SELECT * FROM delegated_tasks WHERE task_id=?",
                                  (expired["task_id"],)).fetchone()
                return {"task": dict(task), "lease_token": token,
                        "attempt": expired["attempt_count"] + 1, "reclaimed": True,
                        "held_attempt": expired["held_attempt"]}
        else:
            task_to_fail = None
            task = db.execute(f"""SELECT t.* FROM delegated_tasks t
                LEFT JOIN worker_task_leases l ON l.task_id=t.task_id
                WHERE t.status='assigned' AND l.task_id IS NULL AND t.assigned_agent_id IN ({these})
                ORDER BY t.created_at,t.task_id LIMIT 1""", enabled).fetchone()
            if task is None:
                return None
            db.execute("""INSERT INTO worker_task_leases
                (task_id,worker_id,lease_token,lease_expires_at,heartbeat_at,
                 attempt_count,retry_count,state,created_at,updated_at)
                VALUES(?,?,?,?,?,1,1,'leased',?,?)""",
                (task["task_id"], worker_id, token, now + LEASE_SECONDS,
                 _now_iso(), _now_iso(), _now_iso()))
            return {"task": dict(task), "lease_token": token, "attempt": 1, "reclaimed": False}
    if task_to_fail:
        task_id, status, agent_id = task_to_fail
        if status in {"assigned", "in_progress"} and agent_id:
            try:
                update_task_status(task_id, "failed", agent_id,
                                   "Worker lease expired and retry limit was reached",
                                   "Execution moved to dead-letter queue for human intervention.")
            except ValueError:
                pass
    return None


def renew_lease(task_id, lease_token, worker_id=WORKER_ID):
    initialize_worker()
    now = _now_epoch()
    with _connect() as db:
        cur = db.execute("""UPDATE worker_task_leases SET lease_expires_at=?,
            heartbeat_at=?,updated_at=? WHERE task_id=? AND worker_id=?
            AND lease_token=? AND state='leased' AND lease_expires_at>?""",
            (now + LEASE_SECONDS, _now_iso(), _now_iso(), task_id, worker_id, lease_token, now))
        return cur.rowcount == 1


def execution_results_for_task(task_id):
    """Return integrity-checked advisory outputs for an authorized task reviewer."""
    import hashlib
    initialize_worker()
    with _connect() as db:
        if not db.execute("SELECT 1 FROM delegated_tasks WHERE task_id=?", (task_id,)).fetchone():
            raise KeyError("Task not found.")
        rows = db.execute("""SELECT attempt,worker_id,result_json,result_sha256,created_at
            FROM worker_execution_results WHERE task_id=? ORDER BY attempt""", (task_id,)).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        raw = item.pop("result_json")
        actual = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        item["integrity_verified"] = hmac_compare_digest(actual, item["result_sha256"])
        try:
            item["result"] = json.loads(raw)
        except json.JSONDecodeError:
            item["result"] = None
            item["integrity_verified"] = False
        results.append(item)
    return {"task_id": task_id, "results": results, "result_count": len(results)}


def hmac_compare_digest(left, right):
    import hmac
    return hmac.compare_digest(left, right)


def _save_result(task_id, attempt, worker_id, lease_token, result):
    import hashlib
    payload = json.dumps(result, ensure_ascii=False, sort_keys=True)
    digest = hashlib.sha256(payload.encode()).hexdigest()
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        lease = db.execute("""SELECT state,lease_token,worker_id,lease_expires_at FROM worker_task_leases
            WHERE task_id=?""", (task_id,)).fetchone()
        if (not lease or lease["state"] != "leased" or lease["lease_token"] != lease_token
                or lease["worker_id"] != worker_id or lease["lease_expires_at"] <= _now_epoch()):
            raise RuntimeError("Worker lease is no longer owned; refusing stale result commit.")
        db.execute("""INSERT OR IGNORE INTO worker_execution_results
            (task_id,attempt,worker_id,result_json,result_sha256,created_at)
            VALUES(?,?,?,?,?,?)""",
            (task_id, attempt, worker_id, payload, digest, _now_iso()))
    return digest


def _complete_claim(task_id, lease_token, worker_id, agent_id, result_summary):
    """Commit task completion, manager-review handoff and lease completion atomically."""
    now = _now_iso()
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        lease = db.execute("""SELECT state,worker_id,lease_token,lease_expires_at
            FROM worker_task_leases WHERE task_id=?""", (task_id,)).fetchone()
        if (not lease or lease["state"] != "leased" or lease["worker_id"] != worker_id
                or lease["lease_token"] != lease_token or lease["lease_expires_at"] <= _now_epoch()):
            raise RuntimeError("Worker lease is no longer owned; refusing stale task completion.")
        if agent_id not in switch.read(db)["agents"]:
            raise switch.RuntimeStoppedError("The EGID agents are switched off.")
        task = db.execute("SELECT * FROM delegated_tasks WHERE task_id=?", (task_id,)).fetchone()
        if not task or task["assigned_agent_id"] != agent_id or task["status"] not in {"assigned", "in_progress"}:
            raise RuntimeError("Task assignment or status changed; refusing stale task completion.")
        review = db.execute("SELECT manager_id FROM task_human_reviews WHERE task_id=?",
                            (task_id,)).fetchone()
        if not review:
            raise RuntimeError("Human manager review assignment is missing; completion is blocked.")
        db.execute("""UPDATE delegated_tasks SET status='completed',updated_at=?,result_summary=?
            WHERE task_id=?""", (now, result_summary.strip(), task_id))
        db.execute("""INSERT INTO task_assignment_audit
            (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            (str(uuid.uuid4()), task_id, "completed", agent_id, agent_id, agent_id,
             "Four-provider advisory execution completed", now,
             json.dumps({"result_summary": result_summary.strip()})))
        db.execute("""UPDATE task_human_reviews SET review_status='pending',updated_at=?
            WHERE task_id=?""", (now, task_id))
        db.execute("""INSERT INTO task_assignment_audit
            (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
            VALUES(?,?, 'human_review_pending', ?, ?, ?, ?, ?, ?)""",
            (str(uuid.uuid4()), task_id, agent_id, agent_id, agent_id,
             "Task output awaits confirmation by its assigned human manager.", now,
             json.dumps({"review_manager_id": review["manager_id"]})))
        cur = db.execute("""UPDATE worker_task_leases SET state='completed',updated_at=?
            WHERE task_id=? AND worker_id=? AND lease_token=? AND state='leased'
            AND lease_expires_at>?""",
            (now, task_id, worker_id, lease_token, _now_epoch()))
        if cur.rowcount != 1:
            raise RuntimeError("Worker lease changed during completion; transaction rolled back.")
    return get_task(task_id)


def _hold_claim(claim, worker_id, held_attempt):
    """The switch went off in the middle. The task waits without losing a try, and with the answer that came, if one did."""
    task_id, agent_id, now = claim["task"]["task_id"], claim["task"]["assigned_agent_id"], _now_iso()
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        held = db.execute("""UPDATE worker_task_leases SET state='retry',worker_id='',lease_token='',lease_expires_at=0,
            next_attempt_at=0,retry_count=MAX(0,retry_count-1),held_attempt=?,last_error='Stopped by the central switch',updated_at=?
            WHERE task_id=? AND worker_id=? AND lease_token=? AND state='leased'""",
            (held_attempt, now, task_id, worker_id, claim["lease_token"])).rowcount == 1
        if held:
            db.execute("""INSERT INTO task_assignment_audit
                (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
                VALUES(?,?,'execution_stopped',?,?,?,?,?,?)""",
                (str(uuid.uuid4()), task_id, agent_id, agent_id, worker_id, "The central switch is off. The task waits.",
                 now, json.dumps({"kept_attempt": held_attempt or None})))
        db.execute("UPDATE worker_heartbeats SET state='idle',current_task_id=NULL,heartbeat_at=? WHERE worker_id=?", (now, worker_id))
    return {"task_id": task_id, "attempt": claim["attempt"], "status": "stopped", "held": held, "human_review_required": True}


def _held_result(task_id, attempt):
    """The answer that came while the switch was off, if it is still the one that was written down."""
    kept = next((row for row in execution_results_for_task(task_id)["results"] if row["attempt"] == attempt), None) if attempt else None
    return kept if kept and kept["integrity_verified"] else None


def execute_claim(claim, worker_id=WORKER_ID):
    task = claim["task"]
    task_id, token, attempt = task["task_id"], claim["lease_token"], claim["attempt"]
    agent_id = task["assigned_agent_id"]
    validate_task_context(task)
    agents = {item["agent_id"]: item for item in list_agents()}
    agent = agents.get(agent_id)
    if not agent or agent["status"] != "active":
        raise RuntimeError("Assigned agent is no longer Active; execution is blocked.")
    profile = get_agent_profile(agent_id)
    kept = _held_result(task_id, claim.get("held_attempt"))
    if not switch.may_run(agent_id):
        return _hold_claim(claim, worker_id, claim["held_attempt"] if kept else 0)
    if task["status"] == "assigned":
        update_task_status(task_id, "in_progress", agent_id, "Durable worker claimed task",
                           "Execution started by the advisory worker.")
    stop = threading.Event()
    lost = threading.Event()

    def maintain_lease():
        while not stop.wait(HEARTBEAT_SECONDS):
            if not renew_lease(task_id, token, worker_id):
                lost.set()
                return
            heartbeat(worker_id, "busy", task_id)

    thread = threading.Thread(target=maintain_lease, daemon=True)
    thread.start()
    try:
        request = (
            f"Assigned internal role: {agent['display_name']} ({agent_id}).\n"
            f"Task type: {task['task_type']}\nTitle: {task['title']}\n"
            f"Task instructions: {task['description']}\n"
            f"Role mission: {profile['mission']}\n"
            f"Required deliverables: {profile['deliverables']}\n"
            f"Role-specific boundaries: {profile['boundaries']}\n"
            "Produce an advisory analysis only. Separate verified evidence, assumptions, "
            "unknowns, risks, recommended next steps, and the human review questions. "
            "Do not perform or claim external actions."
        )
        result = dict(kept["result"] if kept else run_four_model_review(request, ""))
        bounded_providers = []
        for provider_result in result.get("providers", []):
            item = dict(provider_result)
            report_text = str(item.get("report") or "")
            item["report_truncated"] = len(report_text) > 12000
            item["report"] = report_text[:12000]
            item["error"] = str(item.get("error") or "")[:300]
            bounded_providers.append(item)
        result["providers"] = bounded_providers
        if lost.is_set():
            raise RuntimeError("Lease lost during model execution; result was not committed.")
        if result["status"] == "review_unavailable" and not switch.may_run(agent_id):
            return _hold_claim(claim, worker_id, 0)
        if result["status"] == "review_unavailable":
            raise ProviderPoolUnavailableError("No advisory model provider completed; task remains eligible for retry.")
        digest = kept["result_sha256"] if kept else _save_result(task_id, attempt, worker_id, token, result)
        summaries = []
        for item in result["providers"]:
            if item["status"] == "completed":
                summaries.append(f"{item['provider']}: {item['report'][:1400]}")
            else:
                summaries.append(f"{item['provider']}: {item['status']}")
        summary = (f"Advisory review status: {result['status']}. Result SHA-256: {digest}. "
                   + "\n".join(summaries))[:7900]
        try:
            _complete_claim(task_id, token, worker_id, agent_id, summary)
        except switch.RuntimeStoppedError:
            return _hold_claim(claim, worker_id, claim["held_attempt"] if kept else attempt)
        _record_circuit_success()
        with _connect() as db:
            db.execute("""UPDATE worker_heartbeats SET completed_count=completed_count+1,
                state='idle',current_task_id=NULL,heartbeat_at=? WHERE worker_id=?""",
                (_now_iso(), worker_id))
        return {"task_id": task_id, "attempt": attempt, "result_sha256": digest,
                "status": result["status"], "human_review_required": True}
    finally:
        stop.set()
        thread.join(timeout=2)


def fail_claim(claim, error, worker_id=WORKER_ID):
    task = claim["task"]
    task_id, token = task["task_id"], claim["lease_token"]
    message = f"{type(error).__name__}: {str(error)[:500]}"
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        lease = db.execute("""SELECT attempt_count,retry_count,lease_token,lease_expires_at FROM worker_task_leases
            WHERE task_id=? AND worker_id=?""", (task_id, worker_id)).fetchone()
        if not lease or lease["lease_token"] != token or lease["lease_expires_at"] <= _now_epoch():
            return {"accepted": False, "reason": "lease_lost"}
        if isinstance(error, SensitiveTaskContextError) or lease["retry_count"] >= MAX_ATTEMPTS:
            db.execute("""UPDATE worker_task_leases SET state='dead_letter',last_error=?,updated_at=?
                WHERE task_id=?""", (message, _now_iso(), task_id))
            terminal = True
        else:
            delay = min(300, 5 * (2 ** max(0, lease["retry_count"] - 1)))
            db.execute("""UPDATE worker_task_leases SET state='retry',last_error=?,
                next_attempt_at=?,updated_at=? WHERE task_id=?""",
                (message, _now_epoch() + delay, _now_iso(), task_id))
            terminal = False
    if isinstance(error, ProviderPoolUnavailableError):
        _record_circuit_failure(error)
    if terminal:
        current = get_task(task_id)
        if isinstance(error, SensitiveTaskContextError):
            with _connect() as db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("""UPDATE delegated_tasks SET title=?,description=?,updated_at=?
                    WHERE task_id=?""",
                    ("[QUARANTINED: sensitive content removed]",
                     "Potentially sensitive context was removed before model submission. "
                     "A human manager must create a new sanitized task if work should continue.",
                     _now_iso(), task_id))
                db.execute("""INSERT INTO task_assignment_audit
                    (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
                    VALUES(?,?, 'sensitive_context_quarantined', ?, ?, ?, ?, ?, ?)""",
                    (str(uuid.uuid4()), task_id, current["assigned_agent_id"],
                     current["assigned_agent_id"], worker_id,
                     "Potential personal or secret data detected; source text redacted before external model processing.",
                     _now_iso(), json.dumps({"detector": "local_pattern_guard", "provider_submission": False})))
            current = get_task(task_id)
        if current["status"] in {"assigned", "in_progress"}:
            update_task_status(task_id, "failed", current["assigned_agent_id"],
                               "Worker retry limit reached", message)
    with _connect() as db:
        db.execute("""UPDATE worker_heartbeats SET failed_count=failed_count+1,
            state='idle',current_task_id=NULL,heartbeat_at=? WHERE worker_id=?""",
            (_now_iso(), worker_id))
    return {"accepted": True, "dead_letter": terminal, "error": message}


def run_once(worker_id=WORKER_ID):
    heartbeat(worker_id, "idle", None)
    claim = claim_task(worker_id)
    if not claim:
        return {"claimed": False}
    heartbeat(worker_id, "busy", claim["task"]["task_id"])
    try:
        return {"claimed": True, "result": execute_claim(claim, worker_id)}
    except Exception as exc:
        return {"claimed": True, "failure": fail_claim(claim, exc, worker_id)}


def run_forever():
    if os.getenv("EGID_WORKER_ENABLED", "false").lower() != "true":
        raise SystemExit("EGID_WORKER_ENABLED must be explicitly set to true.")
    heartbeat(WORKER_ID, "starting", None)
    poll_seconds = max(2, min(60, int(os.getenv("EGID_WORKER_POLL_SECONDS", "5"))))
    while True:
        result = run_once(WORKER_ID)
        if not result.get("claimed"):
            heartbeat(WORKER_ID, "idle", None)
            time.sleep(poll_seconds)
        else:
            time.sleep(min(5, poll_seconds))


if __name__ == "__main__":
    run_forever()
