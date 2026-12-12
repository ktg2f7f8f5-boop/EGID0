"""Audited advisory task assignment and substitution ledger.

This is a persistent coordination MVP, not a worker executor. It records human/admin
assignments and agent-reported task state. Server-side permissions remain authoritative.
"""
import json
import uuid
from datetime import datetime, timezone

from egid_agents.registry import _connect, list_agents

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
            result_summary TEXT NOT NULL DEFAULT ''
        )""")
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
        db.execute("CREATE INDEX IF NOT EXISTS idx_delegated_tasks_status ON delegated_tasks(status, updated_at)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_task_audit_task_time ON task_assignment_audit(task_id, occurred_at)")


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
                preferred_agent_id: str = ""):
    initialize_delegation()
    if task_type not in TASK_CAPABILITIES:
        raise ValueError("Unsupported task type.")
    if not title.strip() or not requested_by.strip():
        raise ValueError("Task title and requester are required.")
    task_id, now = str(uuid.uuid4()), _now()
    with _connect() as db:
        db.execute("""INSERT INTO delegated_tasks
          (task_id,task_type,title,description,requested_by,original_agent_id,status,created_at,updated_at)
          VALUES(?,?,?,?,?,?,'queued',?,?)""",
          (task_id, task_type, title.strip(), description.strip(), requested_by.strip(),
           preferred_agent_id.strip() or None, now, now))
        db.execute("""INSERT INTO task_assignment_audit
          (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
          VALUES(?,?, 'created', NULL, ?, ?, ?, ?, '{}')""",
          (str(uuid.uuid4()), task_id, preferred_agent_id.strip() or None,
           requested_by.strip(), "Task registered; awaiting eligible assignment.", now))
    return get_task(task_id)


def assign_task(task_id: str, agent_id: str, actor_id: str, reason: str,
                substitute_for_agent_id: str = ""):
    initialize_delegation()
    agents = {a["agent_id"]: a for a in list_agents()}
    if agent_id not in agents:
        raise KeyError("Agent not found.")
    if agents[agent_id]["status"] != "active":
        raise ValueError("Only an Active agent can receive an operational assignment.")
    with _connect() as db:
        task = db.execute("SELECT * FROM delegated_tasks WHERE task_id=?", (task_id,)).fetchone()
        if task is None:
            raise KeyError("Task not found.")
        if task["status"] not in {"queued", "failed", "needs_human_review"}:
            raise ValueError("Task is not in an assignable state.")
        required = TASK_CAPABILITIES[task["task_type"]]
        if required not in ROLE_CAPABILITIES.get(agent_id, set()):
            raise ValueError("Agent capability contract does not cover this task type.")
        previous = task["assigned_agent_id"]
        now = _now()
        db.execute("""UPDATE delegated_tasks SET assigned_agent_id=?,substitute_for_agent_id=?,
          status='assigned',updated_at=? WHERE task_id=?""",
          (agent_id, substitute_for_agent_id.strip() or None, now, task_id))
        db.execute("""INSERT INTO task_assignment_audit
          (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
          VALUES(?,?, 'assigned', ?, ?, ?, ?, ?, ?)""",
          (str(uuid.uuid4()), task_id, previous, agent_id, actor_id.strip(),
           reason.strip(), now, json.dumps({"required_capability": required,
           "substitute_for_agent_id": substitute_for_agent_id.strip() or None})))
    return get_task(task_id)


def update_task_status(task_id: str, status: str, actor_id: str, reason: str,
                       result_summary: str = ""):
    initialize_delegation()
    if status not in TASK_STATES - {"queued", "assigned"}:
        raise ValueError("Unsupported task status transition.")
    with _connect() as db:
        task = db.execute("SELECT * FROM delegated_tasks WHERE task_id=?", (task_id,)).fetchone()
        if task is None:
            raise KeyError("Task not found.")
        if task["status"] not in {"assigned", "in_progress"}:
            raise ValueError("Only assigned or in-progress tasks may change execution status.")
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
    return get_task(task_id)


def get_task(task_id: str):
    initialize_delegation()
    with _connect() as db:
        row = db.execute("SELECT * FROM delegated_tasks WHERE task_id=?", (task_id,)).fetchone()
        if row is None:
            raise KeyError("Task not found.")
        task = dict(row)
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
