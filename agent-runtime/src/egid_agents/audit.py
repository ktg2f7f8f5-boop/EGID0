"""Minimal audit metadata. Prompts and full reports are deliberately not persisted."""
import hashlib
import os
import sqlite3
import uuid
from datetime import datetime, timezone


def _db():
    path = os.getenv("EGID_AGENT_AUDIT_DB", "/data/egid0-agent-audit.sqlite3")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.execute("""CREATE TABLE IF NOT EXISTS review_audit (
        review_id TEXT PRIMARY KEY, created_at TEXT NOT NULL,
        report_sha256 TEXT NOT NULL, status TEXT NOT NULL,
        decision TEXT, reason TEXT, decided_at TEXT, decided_by TEXT
    )""")
    columns = {row[1] for row in conn.execute("PRAGMA table_info(review_audit)").fetchall()}
    if "decided_by" not in columns:
        conn.execute("ALTER TABLE review_audit ADD COLUMN decided_by TEXT")
    conn.commit()
    return conn


def create_review_audit(review: dict):
    review_id = str(uuid.uuid4())
    digest = hashlib.sha256(repr(review).encode("utf-8")).hexdigest()
    with _db() as db:
        db.execute("INSERT INTO review_audit(review_id,created_at,report_sha256,status) VALUES(?,?,?,?)",
                   (review_id, datetime.now(timezone.utc).isoformat(), digest, review.get("status","unknown")))
    return review_id, digest


def get_review_audit(review_id: str):
    with _db() as db:
        row = db.execute("SELECT review_id,created_at,report_sha256,status,decision,reason,decided_at,decided_by "
                         "FROM review_audit WHERE review_id=?", (review_id,)).fetchone()
    if not row:
        return None
    return dict(zip(("review_id","created_at","report_sha256","status","decision","reason","decided_at","decided_by"), row))


def save_decision(review_id: str, decision: str, reason: str, actor_id: str):
    if not actor_id.startswith("human:"):
        raise ValueError("Decision must be attributed to an authenticated human principal.")
    with _db() as db:
        cur = db.execute("UPDATE review_audit SET decision=?,reason=?,decided_at=?,decided_by=? "
                         "WHERE review_id=? AND decision IS NULL",
                         (decision, reason[:2000], datetime.now(timezone.utc).isoformat(),
                          actor_id, review_id))
        return cur.rowcount == 1
