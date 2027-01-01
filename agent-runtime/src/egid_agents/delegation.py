"""Audited advisory task assignment and substitution ledger.

This is a persistent coordination MVP, not a worker executor. It records human/admin
assignments and agent-reported task state. Server-side permissions remain authoritative.
"""
import json
import uuid
from datetime import datetime, timezone

from egid_agents.registry import _connect, list_agents, get_agent_supervision

# Versioned, curated capability map. Adding a skill requires review and tests;
# agents cannot teach themselves new permissions or capability claims.
ROLE_CAPABILITIES = {
    "egid_ai_manager": {"task_coordination", "workflow_triage"},
    "industrial_asset": {"asset_quality", "industrial_asset_analysis"},
    "brokerage": {"brokerage_analysis", "asset_quality"},
    "investor": {"investor_requirements", "project_intake"},
    "experts": {"expert_directory", "expert_matching"},
    "projects": {"project_tracking", "workflow_triage"},
    "services": {"service_quality", "service_catalogue"},
    "knowledge": {"research_synthesis", "source_validation"},
    "quality_compliance": {"quality_audit", "policy_review"},
    "seo": {"seo_analysis", "content_quality"},
    "continuous_improvement": {"improvement_analysis", "workflow_triage"},
    "research_growth_intelligence": {"market_research", "competitor_analysis", "seo_analysis", "growth_strategy"},
    "reverse_engineering_research": {"reverse_engineering", "workflow_analysis", "business_model_analysis"},
    "market_competitor_intelligence": {"market_research", "competitor_analysis", "industrial_sector_analysis"},
    "seo_intelligence": {"seo_analysis", "keyword_research", "content_quality"},
    "marketing_growth": {"growth_strategy", "campaign_analysis", "channel_analysis"},
    "ai_governance_oversight": {"agent_governance", "policy_review", "quality_audit"},
}

TASK_CAPABILITIES = {
    "asset_review": "asset_quality",
    "brokerage_analysis": "brokerage_analysis",
    "investor_intake": "investor_requirements",
    "expert_review": "expert_directory",
    "project_tracking": "project_tracking",
    "service_quality": "service_quality",
    "research_brief": "research_synthesis",
    "quality_audit": "quality_audit",
    "seo_review": "seo_analysis",
    "market_research": "market_research",
    "competitor_analysis": "competitor_analysis",
    "reverse_engineering": "reverse_engineering",
    "growth_strategy": "growth_strategy",
    "agent_governance_review": "agent_governance",
    "workflow_triage": "workflow_triage",
}

class IdempotencyConflictError(ValueError):
    """An idempotency key was reused with a different task payload."""


TASK_STATES = {"queued", "assigned", "in_progress", "completed", "failed", "needs_human_review"}
FINAL_STATES = {"completed", "failed", "needs_human_review"}


def _now():
    return datetime.now(timezone.utc).isoformat()


def initialize_delegation():
    with _connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS delegated_tasks (
            task_id TEXT PRIMARY KEY,
            task_type TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            requested_by TEXT NOT NULL,
            original_agent_id TEXT,
            assigned_agent_id TEXT,
            substitute_for_agent_id TEXT,
            status TEXT NOT NULL CHECK(status IN
              ('queued','assigned','in_progress','completed','failed','needs_human_review')),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            result_summary TEXT NOT NULL DEFAULT '',
            idempotency_key TEXT
        )""")
        task_columns = {row[1] for row in db.execute("PRAGMA table_info(delegated_tasks)").fetchall()}
        if "idempotency_key" not in task_columns:
            db.execute("ALTER TABLE delegated_tasks ADD COLUMN idempotency_key TEXT")
        db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS idx_delegated_tasks_idempotency
            ON delegated_tasks(idempotency_key) WHERE idempotency_key IS NOT NULL""")
        db.execute("""CREATE TABLE IF NOT EXISTS task_assignment_audit (
            event_id TEXT PRIMARY KEY,
            task_id TEXT NOT NULL REFERENCES delegated_tasks(task_id),
            event_type TEXT NOT NULL,
            from_agent_id TEXT,
            to_agent_id TEXT,
            actor_id TEXT NOT NULL,
            reason TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}'
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS task_human_reviews (
            task_id TEXT PRIMARY KEY REFERENCES delegated_tasks(task_id),
            manager_id TEXT NOT NULL,
            backup_manager_id TEXT,
            review_status TEXT NOT NULL CHECK(review_status IN
              ('awaiting_agent_result','pending','confirmed','returned','escalated')),
            reviewer_id TEXT,
            review_reason TEXT,
            reviewed_at TEXT,
            updated_at TEXT NOT NULL
        )""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_task_human_reviews_queue ON task_human_reviews(review_status, updated_at)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_delegated_tasks_status ON delegated_tasks(status, updated_at)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_task_audit_task_time ON task_assignment_audit(task_id, occurred_at)")
        db.execute("""CREATE TRIGGER IF NOT EXISTS task_audit_no_update
          BEFORE UPDATE ON task_assignment_audit
          BEGIN SELECT RAISE(ABORT, 'Task audit events are append-only.'); END""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS task_audit_no_delete
          BEFORE DELETE ON task_assignment_audit
          BEGIN SELECT RAISE(ABORT, 'Task audit events are append-only.'); END""")


def role_catalog():
    agents = {a["agent_id"]: a for a in list_agents()}
    return [{
        "agent_id": agent_id,
        "display_name": agents.get(agent_id, {}).get("display_name", agent_id),
        "purpose": agents.get(agent_id, {}).get("purpose", ""),
        "lifecycle_status": agents.get(agent_id, {}).get("status", "unknown"),
        "capabilities": sorted(capabilities),
        "capability_source": "curated_versioned_role_catalog",
        "self_grant_allowed": False,
    } for agent_id, capabilities in sorted(ROLE_CAPABILITIES.items())]


def eligible_agents(task_type: str, exclude_agent_id: str = ""):
    if task_type not in TASK_CAPABILITIES:
        raise ValueError("Unsupported task type.")
    capability = TASK_CAPABILITIES[task_type]
    active = {a["agent_id"]: a for a in list_agents() if a["status"] == "active"}
    return [{
        "agent_id": agent_id,
        "display_name": active[agent_id]["display_name"],
        "capability": capability,
    } for agent_id, skills in sorted(ROLE_CAPABILITIES.items())
      if agent_id in active and agent_id != exclude_agent_id and capability in skills]


def create_task(task_type: str, title: str, description: str, requested_by: str,
                preferred_agent_id: str = "", idempotency_key: str = ""):
    initialize_delegation()
    if task_type not in TASK_CAPABILITIES:
        raise ValueError("Unsupported task type.")
    requested_by = requested_by.strip()
    title = title.strip()
    description = description.strip()
    idempotency_key = idempotency_key.strip()
    if not title or not requested_by.startswith("human:") or len(requested_by) <= 6:
        raise ValueError("Task title and authenticated human requester are required.")
    if idempotency_key and not 8 <= len(idempotency_key) <= 128:
        raise ValueError("Idempotency key must contain 8-128 characters.")
    task_id, now = str(uuid.uuid4()), _now()
    existing_task_id = None
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if idempotency_key:
            existing = db.execute("SELECT * FROM delegated_tasks WHERE idempotency_key=?",
                                  (idempotency_key,)).fetchone()
            if existing:
                same_request = (
                    existing["task_type"] == task_type
                    and existing["title"] == title
                    and existing["description"] == description
                    and existing["requested_by"] == requested_by
                    and existing["original_agent_id"] == (preferred_agent_id.strip() or None)
                )
                if not same_request:
                    raise IdempotencyConflictError("Idempotency key was already used for a different task request.")
                existing_task_id = existing["task_id"]
        if existing_task_id is None:
            db.execute("""INSERT INTO delegated_tasks
              (task_id,task_type,title,description,requested_by,original_agent_id,status,
               created_at,updated_at,idempotency_key)
              VALUES(?,?,?,?,?,?,'queued',?,?,?)""",
              (task_id, task_type, title, description, requested_by,
               preferred_agent_id.strip() or None, now, now, idempotency_key or None))
            db.execute("""INSERT INTO task_assignment_audit
              (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
              VALUES(?,?, 'created', NULL, ?, ?, ?, ?, '{}')""",
              (str(uuid.uuid4()), task_id, preferred_agent_id.strip() or None,
               requested_by, "Task registered; awaiting eligible assignment.", now))
    return get_task(existing_task_id or task_id)


def assign_task(task_id: str, agent_id: str, actor_id: str, reason: str,
                substitute_for_agent_id: str = "", authorized_owner_ids=None):
    initialize_delegation()
    agents = {a["agent_id"]: a for a in list_agents()}
    if agent_id not in agents:
        raise KeyError("Agent not found.")
    if agents[agent_id]["status"] != "active":
        raise ValueError("Only an Active agent can receive an operational assignment.")
    supervision = get_agent_supervision(agent_id)
    if not supervision.get("manager_id"):
        raise ValueError("Agent has no direct human manager; operational assignment is blocked.")
    actor_id = actor_id.strip()
    if not actor_id.startswith("human:") or len(actor_id) <= 6 or not reason.strip():
        raise ValueError("Assignment requires an authenticated human principal and a reason.")
    owners = set(authorized_owner_ids or [])
    if substitute_for_agent_id.strip() == agent_id:
        raise ValueError("A substitute must be a different agent from the agent being covered.")
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        task = db.execute("SELECT * FROM delegated_tasks WHERE task_id=?", (task_id,)).fetchone()
        if task is None:
            raise KeyError("Task not found.")
        review = db.execute("SELECT * FROM task_human_reviews WHERE task_id=?", (task_id,)).fetchone()
        assignable = task["status"] in {"queued", "failed", "needs_human_review"}
        if task["status"] == "completed" and review and review["review_status"] in {"pending", "returned", "escalated"}:
            assignable = True
        if not assignable or (review and review["review_status"] == "confirmed"):
            raise ValueError("Task is not in an assignable state or has already been confirmed.")
        if str(task["title"]).startswith("[QUARANTINED:"):
            raise ValueError("Quarantined task context cannot be reassigned; create a new sanitized task.")
        previous_manager_id = review["manager_id"] if review else None
        previous_backup_manager_id = review["backup_manager_id"] if review else None
        permitted_reviewers = ({review["manager_id"], review["backup_manager_id"]} if review
                               else {supervision["manager_id"], supervision.get("backup_manager_id")})
        if actor_id not in permitted_reviewers and actor_id not in owners:
            raise PermissionError("Only the task's assigned manager, backup manager, or configured EGID owner may reassign it.")
        if review and review["review_status"] == "escalated" and actor_id not in owners:
            raise PermissionError("An escalated task waits for the EGID owner.")
        required = TASK_CAPABILITIES[task["task_type"]]
        if required not in ROLE_CAPABILITIES.get(agent_id, set()):
            raise ValueError("Agent capability contract does not cover this task type.")
        previous = task["assigned_agent_id"]
        covered_agent = substitute_for_agent_id.strip()
        if covered_agent and covered_agent not in {
            previous, task["original_agent_id"]
        }:
            raise ValueError("Substitution target must match the original or previous assignee.")
        now = _now()
        db.execute("""UPDATE delegated_tasks SET assigned_agent_id=?,substitute_for_agent_id=?,
          status='assigned',result_summary='',updated_at=? WHERE task_id=?""",
          (agent_id, substitute_for_agent_id.strip() or None, now, task_id))
        db.execute("""INSERT INTO task_assignment_audit
          (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
          VALUES(?,?, 'assigned', ?, ?, ?, ?, ?, ?)""",
          (str(uuid.uuid4()), task_id, previous, agent_id, actor_id,
           reason.strip(), now, json.dumps({"required_capability": required,
           "substitute_for_agent_id": substitute_for_agent_id.strip() or None,
           "previous_manager_id": previous_manager_id,
           "previous_backup_manager_id": previous_backup_manager_id,
           "human_manager_id": supervision["manager_id"],
           "backup_manager_id": supervision.get("backup_manager_id")})))
        worker_table = db.execute("""SELECT 1 FROM sqlite_master
            WHERE type='table' AND name='worker_task_leases'""").fetchone()
        if worker_table:
            worker_columns = {row[1] for row in db.execute("PRAGMA table_info(worker_task_leases)").fetchall()}
            if "retry_count" not in worker_columns:
                db.execute("ALTER TABLE worker_task_leases ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0")
                db.execute("UPDATE worker_task_leases SET retry_count=attempt_count WHERE attempt_count>0")
            if "next_attempt_at" not in worker_columns:
                db.execute("ALTER TABLE worker_task_leases ADD COLUMN next_attempt_at INTEGER NOT NULL DEFAULT 0")
            if "held_attempt" not in worker_columns:
                db.execute("ALTER TABLE worker_task_leases ADD COLUMN held_attempt INTEGER NOT NULL DEFAULT 0")
            db.execute("""UPDATE worker_task_leases SET worker_id='',lease_token='',
                lease_expires_at=0,heartbeat_at=?,retry_count=0,next_attempt_at=0,held_attempt=0,
                state='retry',last_error='Requeued by authorized human reassignment',updated_at=?
                WHERE task_id=?""", (now, now, task_id))
        db.execute("""INSERT INTO task_human_reviews
          (task_id,manager_id,backup_manager_id,review_status,updated_at)
          VALUES(?,?,?,'awaiting_agent_result',?)
          ON CONFLICT(task_id) DO UPDATE SET manager_id=excluded.manager_id,
            backup_manager_id=excluded.backup_manager_id,
            review_status='awaiting_agent_result',reviewer_id=NULL,
            review_reason=NULL,reviewed_at=NULL,updated_at=excluded.updated_at""",
          (task_id, supervision["manager_id"], supervision.get("backup_manager_id"), now))
    return get_task(task_id)


def update_task_status(task_id: str, status: str, actor_id: str, reason: str,
                       result_summary: str = ""):
    initialize_delegation()
    if status not in TASK_STATES - {"queued", "assigned"}:
        raise ValueError("Unsupported task status transition.")
    if not actor_id.strip() or not reason.strip():
        raise ValueError("Status actor and reason are required.")
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        task = db.execute("SELECT * FROM delegated_tasks WHERE task_id=?", (task_id,)).fetchone()
        if task is None:
            raise KeyError("Task not found.")
        if task["status"] not in {"assigned", "in_progress"}:
            raise ValueError("Only assigned or in-progress tasks may change execution status.")
        if task["status"] == "assigned" and status not in {"in_progress", "failed", "needs_human_review"}:
            raise ValueError("An assigned task must start before it can be completed.")
        if not task["assigned_agent_id"]:
            raise ValueError("Task has no assigned agent.")
        if status == "completed" and not result_summary.strip():
            raise ValueError("A completion summary is required.")
        now = _now()
        db.execute("UPDATE delegated_tasks SET status=?,updated_at=?,result_summary=? WHERE task_id=?",
                   (status, now, result_summary.strip(), task_id))
        db.execute("""INSERT INTO task_assignment_audit
          (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
          VALUES(?,?,?,?,?,?,?,?,?)""",
          (str(uuid.uuid4()), task_id, status, task["assigned_agent_id"],
           task["assigned_agent_id"], actor_id.strip(), reason.strip(), now,
           json.dumps({"result_summary": result_summary.strip()})))
        if status in {"completed", "failed", "needs_human_review"}:
            db.execute("""UPDATE task_human_reviews SET review_status='pending',updated_at=?
                          WHERE task_id=?""", (now, task_id))
            db.execute("""INSERT INTO task_assignment_audit
              (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
              VALUES(?,?, 'human_review_pending', ?, ?, ?, ?, ?, ?)""",
              (str(uuid.uuid4()), task_id, task["assigned_agent_id"], task["assigned_agent_id"],
               actor_id.strip(), "Task output awaits confirmation by its assigned human manager.",
               now, json.dumps({"review_manager_id": db.execute(
                   "SELECT manager_id FROM task_human_reviews WHERE task_id=?", (task_id,)
               ).fetchone()["manager_id"]})))
    return get_task(task_id)


def get_task(task_id: str):
    initialize_delegation()
    with _connect() as db:
        row = db.execute("SELECT * FROM delegated_tasks WHERE task_id=?", (task_id,)).fetchone()
        if row is None:
            raise KeyError("Task not found.")
        task = dict(row)
        review = db.execute("SELECT * FROM task_human_reviews WHERE task_id=?", (task_id,)).fetchone()
        task["human_review"] = dict(review) if review else None
        task["events"] = [dict(e) for e in db.execute(
            """SELECT event_id,event_type,from_agent_id,to_agent_id,actor_id,reason,
               occurred_at,metadata_json FROM task_assignment_audit
               WHERE task_id=? ORDER BY occurred_at,event_id""", (task_id,)).fetchall()]
    return task


def list_tasks(status: str = "", limit: int = 100):
    initialize_delegation()
    limit = max(1, min(int(limit), 500))
    with _connect() as db:
        if status:
            rows = db.execute("SELECT task_id FROM delegated_tasks WHERE status=? ORDER BY created_at DESC LIMIT ?",
                              (status, limit)).fetchall()
        else:
            rows = db.execute("SELECT task_id FROM delegated_tasks ORDER BY created_at DESC LIMIT ?",
                              (limit,)).fetchall()
    return [get_task(row["task_id"]) for row in rows]


def task_performance_report(start_utc: str = "", end_utc: str = ""):
    """Aggregate task outcomes by the agent that actually executed each assignment.

    This is an operational task-quality report, not an employee/agent ranking.
    All filters apply to immutable audit-event timestamps (UTC ISO-8601).
    """
    initialize_delegation()
    with _connect() as db:
        rows = db.execute(
            """SELECT task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,
                      occurred_at,metadata_json
               FROM task_assignment_audit ORDER BY occurred_at,event_id"""
        ).fetchall()

    events = []
    for row in rows:
        event = dict(row)
        if start_utc and event["occurred_at"] < start_utc:
            continue
        if end_utc and event["occurred_at"] > end_utc:
            continue
        try:
            event["metadata"] = json.loads(event.pop("metadata_json") or "{}")
        except (TypeError, json.JSONDecodeError):
            event["metadata"] = {}
        events.append(event)

    stats = {}
    def bucket(agent_id):
        if not agent_id:
            return None
        return stats.setdefault(agent_id, {
            "agent_id": agent_id, "assignments": 0, "completed": 0,
            "failed": 0, "needs_human_review": 0, "substitutions": 0,
            "processing_seconds_samples": [],
        })

    active_attempt = {}
    for event in events:
        kind = event["event_type"]
        task_id = event["task_id"]
        if kind == "assigned":
            agent_id = event["to_agent_id"]
            item = bucket(agent_id)
            if item is not None:
                item["assignments"] += 1
                if event["metadata"].get("substitute_for_agent_id"):
                    item["substitutions"] += 1
            active_attempt[task_id] = {"agent_id": agent_id, "started_at": None}
        elif kind == "in_progress":
            attempt = active_attempt.get(task_id)
            if attempt and attempt["agent_id"] == event["to_agent_id"]:
                attempt["started_at"] = event["occurred_at"]
        elif kind in {"completed", "failed", "needs_human_review"}:
            agent_id = event["to_agent_id"]
            item = bucket(agent_id)
            if item is not None:
                item[kind] += 1
                attempt = active_attempt.get(task_id)
                if attempt and attempt["agent_id"] == agent_id and attempt["started_at"]:
                    try:
                        begin = datetime.fromisoformat(attempt["started_at"])
                        finish = datetime.fromisoformat(event["occurred_at"])
                        item["processing_seconds_samples"].append(
                            max(0.0, (finish - begin).total_seconds())
                        )
                    except ValueError:
                        pass
            active_attempt.pop(task_id, None)

    output = []
    for agent_id in sorted(stats):
        item = stats[agent_id]
        terminal = item["completed"] + item["failed"] + item["needs_human_review"]
        samples = item.pop("processing_seconds_samples")
        item["terminal_outcomes"] = terminal
        item["completion_rate"] = (
            round(item["completed"] / terminal, 4) if terminal else None
        )
        item["average_processing_seconds"] = (
            round(sum(samples) / len(samples), 2) if samples else None
        )
        item["duration_sample_size"] = len(samples)
        output.append(item)

    return {
        "report_type": "agent_task_execution_quality",
        "generated_at_utc": _now(),
        "period": {"start_utc": start_utc or None, "end_utc": end_utc or None},
        "time_basis": "immutable_task_audit_event_timestamps",
        "agent_metrics": output,
        "totals": {
            "assignment_events": sum(x["assignments"] for x in output),
            "completed": sum(x["completed"] for x in output),
            "failed": sum(x["failed"] for x in output),
            "needs_human_review": sum(x["needs_human_review"] for x in output),
            "substitutions": sum(x["substitutions"] for x in output),
        },
        "limitations": [
            "Only tasks recorded in this runtime are included.",
            "No worker telemetry or external source data is inferred.",
            "A task is attributed to the agent recorded as its actual assignee.",
            "Metrics are operational signals, not standalone personnel or lifecycle decisions.",
        ],
    }



def list_human_review_queue(limit: int = 100, reviewer_id: str = "",
                            include_all: bool = False):
    initialize_delegation()
    limit = max(1, min(int(limit), 500))
    if not include_all and (not reviewer_id.startswith("human:") or len(reviewer_id) <= 6):
        raise ValueError("A human reviewer identity is required to filter the review queue.")
    with _connect() as db:
        if include_all:
            rows = db.execute("""SELECT task_id FROM task_human_reviews
                WHERE review_status IN ('pending','returned','escalated')
                ORDER BY updated_at ASC LIMIT ?""", (limit,)).fetchall()
        else:
            rows = db.execute("""SELECT task_id FROM task_human_reviews
                WHERE review_status IN ('pending','returned','escalated')
                AND (manager_id=? OR backup_manager_id=?)
                ORDER BY updated_at ASC LIMIT ?""",
                (reviewer_id, reviewer_id, limit)).fetchall()
    return [get_task(row["task_id"]) for row in rows]


def review_task(task_id: str, reviewer_id: str, decision: str, reason: str,
                authorized_owner_ids=None, authorized_admin_ids=None, expected_updated_at: str = ""):
    """One decision for one state of the review. `expected_updated_at` is the state that the reviewer read: when it is no longer that one, nothing is recorded."""
    initialize_delegation()
    reviewer_id = reviewer_id.strip()
    reason = reason.strip()
    if decision not in {"confirm", "return", "escalate"}:
        raise ValueError("Unsupported human review decision.")
    if not reviewer_id.startswith("human:") or len(reviewer_id) <= 6:
        raise ValueError("Reviewer must be an authenticated human principal.")
    if len(reason) < 3:
        raise ValueError("A meaningful review reason is required.")
    owners = set(authorized_owner_ids or [])
    admins = set(authorized_admin_ids or [])
    now = _now()
    with _connect() as db:
        db.execute("BEGIN IMMEDIATE")
        task = db.execute("SELECT * FROM delegated_tasks WHERE task_id=?", (task_id,)).fetchone()
        if task is None:
            raise KeyError("Task not found.")
        review = db.execute("SELECT * FROM task_human_reviews WHERE task_id=?", (task_id,)).fetchone()
        if review is None:
            raise ValueError("Task has no human review assignment.")
        if review["review_status"] not in {"pending", "returned", "escalated"}:
            raise ValueError("Task is not awaiting a human review decision.")
        permitted = {review["manager_id"], review["backup_manager_id"]}
        is_assigned_manager = reviewer_id in permitted
        is_owner = reviewer_id in owners
        is_operations_admin = reviewer_id in admins
        if not (is_assigned_manager or is_owner or (decision == "escalate" and is_operations_admin)):
            raise PermissionError("Confirm/return requires the assigned manager, backup manager, or EGID owner. Operations administrators may escalate only.")
        if expected_updated_at and review["updated_at"] != expected_updated_at:
            raise ValueError("The review changed after it was read. Read the task again.")
        if review["review_status"] == "escalated" and (not is_owner or decision == "escalate"):
            raise PermissionError("An escalated task waits for the decision of the EGID owner.")
        if review["review_status"] == "returned" and decision != "escalate":
            raise ValueError("The task was returned. It needs a new result before the next decision.")
        status = {"confirm": "confirmed", "return": "returned", "escalate": "escalated"}[decision]
        db.execute("""UPDATE task_human_reviews SET review_status=?,reviewer_id=?,
            review_reason=?,reviewed_at=?,updated_at=? WHERE task_id=?""",
            (status, reviewer_id, reason, now, now, task_id))
        if decision == "return":
            db.execute("UPDATE delegated_tasks SET status='needs_human_review',updated_at=? WHERE task_id=?",
                       (now, task_id))
        db.execute("""INSERT INTO task_assignment_audit
            (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            (str(uuid.uuid4()), task_id, "human_review_" + status,
             task["assigned_agent_id"], task["assigned_agent_id"], reviewer_id, reason, now,
             json.dumps({"decision": decision, "review_manager_id": review["manager_id"]})))
    return get_task(task_id)
