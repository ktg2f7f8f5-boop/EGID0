"""Internal EGID agent registry and human-controlled lifecycle state machine.

This module manages metadata only. It does not start workers, grant tools, or execute
business actions. Agent capabilities remain deny-by-default and server-enforced elsewhere.
"""
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone

DB_PATH_ENV = "EGID_AGENT_AUDIT_DB"

INITIAL_AGENTS = [
    ("egid_ai_manager", "EGID AI Manager", "Internal orchestration and task routing"),
    ("industrial_asset", "Industrial Asset Analyst", "Internal asset data quality and completeness"),
    ("brokerage", "Brokerage Analyst", "Internal brokerage workflow and pipeline analysis"),
    ("investor", "Investor Requirements Analyst", "Internal investor/project requirement analysis"),
    ("experts", "Expert Directory Analyst", "Internal expert profile completeness and matching"),
    ("projects", "Project Workflow Analyst", "Internal project milestone and dependency analysis"),
    ("services", "Services Quality Analyst", "Internal service catalogue and request quality"),
    ("knowledge", "Knowledge and Research Analyst", "Approved knowledge retrieval and sourced research"),
    ("quality_compliance", "Quality and Compliance Auditor", "Internal quality, policy and control review"),
    ("seo", "SEO and Search Quality Analyst", "Internal search visibility and content quality"),
    ("continuous_improvement", "Continuous Improvement Analyst", "Cross-platform internal improvement analysis"),
    ("research_growth_intelligence", "Research, Reverse Engineering and Growth Intelligence", "Internal research, market requirements, SEO and marketing strategy drafts"),
    ("reverse_engineering_research", "Reverse Engineering and Applied Research Analyst", "Authorized systems, product, workflow and business-model analysis"),
    ("market_competitor_intelligence", "Market and Competitor Intelligence Analyst", "Sourced industrial market, competitor and opportunity analysis"),
    ("seo_intelligence", "SEO Intelligence Analyst", "Keyword intent, technical SEO and organic visibility analysis"),
    ("marketing_growth", "Marketing and Growth Analyst", "Campaign planning, channel analysis and growth measurement drafts"),
    ("ai_governance_oversight", "AI Governance and Oversight Supervisor", "Independent advisory monitoring of agent policy, quality, evidence and lifecycle compliance"),
]

ALLOWED_TRANSITIONS = {
    "draft": {"testing", "retired"},
    "testing": {"draft", "approved", "paused", "retired"},
    "approved": {"active", "testing", "paused", "retired"},
    "active": {"paused", "maintenance", "retired"},
    "paused": {"testing", "approved", "maintenance", "retired"},
    "maintenance": {"testing", "paused", "retired"},
    "retired": set(),
}


def _connect():
    path = os.getenv(DB_PATH_ENV, "/data/egid0-agent-audit.sqlite3")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def initialize_registry():
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS agent_registry (
            agent_id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            purpose TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN
              ('draft','testing','approved','active','paused','maintenance','retired')),
            version TEXT NOT NULL DEFAULT '0.1.0',
            internal_only INTEGER NOT NULL DEFAULT 1 CHECK(internal_only=1),
            customer_contact INTEGER NOT NULL DEFAULT 0 CHECK(customer_contact=0),
            decision_authority INTEGER NOT NULL DEFAULT 0 CHECK(decision_authority=0),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_transition_id TEXT
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS agent_lifecycle_audit (
            event_id TEXT PRIMARY KEY,
            agent_id TEXT NOT NULL REFERENCES agent_registry(agent_id),
            from_status TEXT NOT NULL,
            to_status TEXT NOT NULL,
            actor TEXT NOT NULL,
            reason TEXT NOT NULL,
            evidence_ref TEXT,
            created_at TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS agent_supervision (
            agent_id TEXT PRIMARY KEY REFERENCES agent_registry(agent_id),
            manager_id TEXT,
            backup_manager_id TEXT,
            escalation_authority TEXT NOT NULL DEFAULT 'egid_owner_and_senior_management',
            scope TEXT NOT NULL DEFAULT 'full_agent_workflow_review',
            assigned_by TEXT,
            assignment_reason TEXT,
            effective_at TEXT,
            updated_at TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS agent_supervision_audit (
            event_id TEXT PRIMARY KEY,
            agent_id TEXT NOT NULL REFERENCES agent_registry(agent_id),
            manager_id TEXT NOT NULL,
            backup_manager_id TEXT,
            escalation_authority TEXT NOT NULL,
            scope TEXT NOT NULL,
            assigned_by TEXT NOT NULL,
            reason TEXT NOT NULL,
            effective_at TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS lifecycle_audit_no_update
            BEFORE UPDATE ON agent_lifecycle_audit BEGIN
            SELECT RAISE(ABORT, 'Agent lifecycle audit is append-only');
        END""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS lifecycle_audit_no_delete
            BEFORE DELETE ON agent_lifecycle_audit BEGIN
            SELECT RAISE(ABORT, 'Agent lifecycle audit is append-only');
        END""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS supervision_audit_no_update
            BEFORE UPDATE ON agent_supervision_audit BEGIN
            SELECT RAISE(ABORT, 'supervision audit is append-only');
        END""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS supervision_audit_no_delete
            BEFORE DELETE ON agent_supervision_audit BEGIN
            SELECT RAISE(ABORT, 'supervision audit is append-only');
        END""")
        for agent_id, name, purpose in INITIAL_AGENTS:
            db.execute("""INSERT OR IGNORE INTO agent_registry
              (agent_id,display_name,purpose,status,version,internal_only,
               customer_contact,decision_authority,created_at,updated_at)
              VALUES(?,?,?,'draft','0.1.0',1,0,0,?,?)""",
              (agent_id, name, purpose, now, now))


def list_agents():
    initialize_registry()
    with _connect() as db:
        rows = db.execute("""SELECT agent_id,display_name,purpose,status,version,
            internal_only,customer_contact,decision_authority,created_at,updated_at
            FROM agent_registry ORDER BY agent_id""").fetchall()
    return [dict(row) for row in rows]


def transition_agent(agent_id: str, target: str, actor: str, reason: str,
                     evidence_ref: str = ""):
    initialize_registry()
    if target not in ALLOWED_TRANSITIONS:
        raise ValueError("Unsupported lifecycle status.")
    now = datetime.now(timezone.utc).isoformat()
    event_id = str(uuid.uuid4())
    with _connect() as db:
        row = db.execute("SELECT status FROM agent_registry WHERE agent_id=?",
                         (agent_id,)).fetchone()
        if row is None:
            raise KeyError("Agent not found.")
        current = row["status"]
        if target not in ALLOWED_TRANSITIONS[current]:
            raise ValueError(f"Transition {current} -> {target} is not allowed.")
        if target == "active":
            if not evidence_ref.strip():
                raise ValueError("Activation requires a human approval and certification evidence reference.")
            supervision = db.execute(
                "SELECT manager_id FROM agent_supervision WHERE agent_id=?", (agent_id,)
            ).fetchone()
            if supervision is None or not supervision["manager_id"]:
                raise ValueError("Activation requires an assigned direct human manager. Owner/senior-management escalation remains the fallback, not a substitute for direct supervision.")
        db.execute("""UPDATE agent_registry SET status=?,updated_at=?,last_transition_id=?
                      WHERE agent_id=? AND status=?""",
                   (target, now, event_id, agent_id, current))
        db.execute("""INSERT INTO agent_lifecycle_audit
          (event_id,agent_id,from_status,to_status,actor,reason,evidence_ref,created_at)
          VALUES(?,?,?,?,?,?,?,?)""",
          (event_id, agent_id, current, target, actor, reason.strip(),
           evidence_ref.strip() or None, now))
    return {"event_id": event_id, "agent_id": agent_id, "from_status": current,
            "to_status": target, "actor": actor, "reason": reason.strip(),
            "evidence_ref": evidence_ref.strip() or None, "created_at": now}


def lifecycle_history(agent_id: str):
    initialize_registry()
    with _connect() as db:
        exists = db.execute("SELECT 1 FROM agent_registry WHERE agent_id=?",
                            (agent_id,)).fetchone()
        if exists is None:
            raise KeyError("Agent not found.")
        rows = db.execute("""SELECT event_id,agent_id,from_status,to_status,actor,
            reason,evidence_ref,created_at FROM agent_lifecycle_audit
            WHERE agent_id=? ORDER BY created_at,event_id""", (agent_id,)).fetchall()
    return [dict(row) for row in rows]



def get_agent_supervision(agent_id: str):
    initialize_registry()
    with _connect() as db:
        exists = db.execute("SELECT 1 FROM agent_registry WHERE agent_id=?",
                            (agent_id,)).fetchone()
        if exists is None:
            raise KeyError("Agent not found.")
        row = db.execute("""SELECT agent_id,manager_id,backup_manager_id,
            escalation_authority,scope,assigned_by,assignment_reason,effective_at,updated_at
            FROM agent_supervision WHERE agent_id=?""", (agent_id,)).fetchone()
    if row is None:
        return {"agent_id": agent_id, "manager_id": None, "backup_manager_id": None,
                "escalation_authority": "egid_owner_and_senior_management",
                "scope": "full_agent_workflow_review", "assignment_status": "unassigned_default_escalation"}
    result = dict(row)
    result["assignment_status"] = "assigned" if result["manager_id"] else "unassigned_default_escalation"
    return result


def list_agent_supervision():
    initialize_registry()
    agents = {row["agent_id"]: row for row in list_agents()}
    with _connect() as db:
        ids = db.execute("SELECT agent_id FROM agent_registry ORDER BY agent_id").fetchall()
    items = []
    for row in ids:
        item = get_agent_supervision(row["agent_id"])
        agent = agents[row["agent_id"]]
        item["display_name"] = agent["display_name"]
        item["purpose"] = agent["purpose"]
        item["lifecycle_status"] = agent["status"]
        item["version"] = agent["version"]
        items.append(item)
    return items


def assign_human_manager(agent_id: str, manager_id: str, assigned_by: str,
                         reason: str, scope: str = "full_agent_workflow_review",
                         backup_manager_id: str = ""):
    initialize_registry()
    manager_id = manager_id.strip()
    backup_manager_id = backup_manager_id.strip()
    assigned_by = assigned_by.strip()
    reason = reason.strip()
    scope = scope.strip()
    if not manager_id.startswith("human:") or len(manager_id) <= 6:
        raise ValueError("manager_id must identify a human principal using the human:<id> format.")
    if backup_manager_id and (not backup_manager_id.startswith("human:") or len(backup_manager_id) <= 6):
        raise ValueError("backup_manager_id must identify a human principal using the human:<id> format.")
    if manager_id == backup_manager_id and backup_manager_id:
        raise ValueError("Direct and backup managers must be different human principals.")
    if not assigned_by.startswith("human:") or len(assigned_by) <= 6:
        raise ValueError("assigned_by must be an authenticated human principal using the human:<id> format.")
    if len(reason) < 3 or len(scope) < 3:
        raise ValueError("A meaningful reason and review scope are required.")
    now = datetime.now(timezone.utc).isoformat()
    event_id = str(uuid.uuid4())
    with _connect() as db:
        if not db.execute("SELECT 1 FROM agent_registry WHERE agent_id=?", (agent_id,)).fetchone():
            raise KeyError("Agent not found.")
        db.execute("""INSERT INTO agent_supervision
            (agent_id,manager_id,backup_manager_id,escalation_authority,scope,
             assigned_by,assignment_reason,effective_at,updated_at)
            VALUES(?,?,?,'egid_owner_and_senior_management',?,?,?,?,?)
            ON CONFLICT(agent_id) DO UPDATE SET manager_id=excluded.manager_id,
             backup_manager_id=excluded.backup_manager_id,scope=excluded.scope,
             assigned_by=excluded.assigned_by,assignment_reason=excluded.assignment_reason,
             effective_at=excluded.effective_at,updated_at=excluded.updated_at""",
            (agent_id, manager_id, backup_manager_id or None, scope,
             assigned_by, reason, now, now))
        db.execute("""INSERT INTO agent_supervision_audit
            (event_id,agent_id,manager_id,backup_manager_id,escalation_authority,
             scope,assigned_by,reason,effective_at,created_at)
            VALUES(?,?,?,?,'egid_owner_and_senior_management',?,?,?,?,?)""",
            (event_id, agent_id, manager_id, backup_manager_id or None,
             scope, assigned_by, reason, now, now))
        transferred_reviews = 0
        has_reviews = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='task_human_reviews'"
        ).fetchone()
        has_task_audit = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='task_assignment_audit'"
        ).fetchone()
        if has_reviews and has_task_audit:
            pending = db.execute("""SELECT task_id,manager_id,backup_manager_id FROM task_human_reviews
                WHERE task_id IN (SELECT task_id FROM delegated_tasks WHERE assigned_agent_id=?)
                AND review_status IN ('awaiting_agent_result','pending','returned','escalated')""",
                (agent_id,)).fetchall()
            for review in pending:
                if (review["manager_id"] == manager_id and
                        (review["backup_manager_id"] or "") == (backup_manager_id or "")):
                    continue
                task_row = db.execute(
                    "SELECT assigned_agent_id FROM delegated_tasks WHERE task_id=?",
                    (review["task_id"],)
                ).fetchone()
                db.execute("""UPDATE task_human_reviews SET manager_id=?,backup_manager_id=?,
                    updated_at=? WHERE task_id=?""",
                    (manager_id, backup_manager_id or None, now, review["task_id"]))
                db.execute("""INSERT INTO task_assignment_audit
                    (event_id,task_id,event_type,from_agent_id,to_agent_id,actor_id,reason,occurred_at,metadata_json)
                    VALUES(?,?,'human_review_manager_reassigned',?,?,?,?,?,?)""",
                    (str(uuid.uuid4()), review["task_id"],
                     task_row["assigned_agent_id"] if task_row else agent_id,
                     task_row["assigned_agent_id"] if task_row else agent_id,
                     assigned_by, "Open task review transferred with agent manager reassignment.",
                     now, json.dumps({"previous_manager_id": review["manager_id"],
                                      "new_manager_id": manager_id,
                                      "new_backup_manager_id": backup_manager_id or None})))
                transferred_reviews += 1
    return {"event_id": event_id, **get_agent_supervision(agent_id),
            "transferred_open_reviews": transferred_reviews,
            "reason": reason, "created_at": now}


def human_supervision_history(agent_id: str):
    initialize_registry()
    with _connect() as db:
        if not db.execute("SELECT 1 FROM agent_registry WHERE agent_id=?", (agent_id,)).fetchone():
            raise KeyError("Agent not found.")
        rows = db.execute("""SELECT event_id,agent_id,manager_id,backup_manager_id,
            escalation_authority,scope,assigned_by,reason,effective_at,created_at
            FROM agent_supervision_audit WHERE agent_id=? ORDER BY created_at,event_id""",
            (agent_id,)).fetchall()
    return [dict(row) for row in rows]
