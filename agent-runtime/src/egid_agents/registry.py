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
        if target == "active" and not evidence_ref.strip():
            raise ValueError("Activation requires a human approval and certification evidence reference.")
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
