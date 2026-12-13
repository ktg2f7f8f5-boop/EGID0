"""Transactional audit metadata; reports are represented by canonical content digests only."""
import hashlib
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from egid_agents.safety import sanitize_text


@contextmanager
def _db():
    path = os.getenv("EGID_AGENT_AUDIT_DB", "/data/egid0-agent-audit.sqlite3")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.execute("PRAGMA busy_timeout = 10000")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("""CREATE TABLE IF NOT EXISTS review_audit (
        review_id TEXT PRIMARY KEY, created_at TEXT NOT NULL,
        report_sha256 TEXT NOT NULL, status TEXT NOT NULL,
        decision TEXT, reason TEXT, decided_at TEXT
    )""")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def report_digest(review: dict) -> str:
    canonical = json.dumps(review, sort_keys=True, ensure_ascii=False,
                           separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def create_review_audit(review: dict):
    review_id = str(uuid.uuid4())
    digest = report_digest(review)
    with _db() as db:
        db.execute(
            "INSERT INTO review_audit(review_id,created_at,report_sha256,status) VALUES(?,?,?,?)",
            (review_id, datetime.now(timezone.utc).isoformat(),
             digest, review.get("status", "unknown")),
        )
    return review_id, digest


def get_review_audit(review_id: str):
    with _db() as db:
        row = db.execute(
            "SELECT review_id,created_at,report_sha256,status,decision,reason,decided_at "
            "FROM review_audit WHERE review_id=?", (review_id,)
        ).fetchone()
    if not row:
        return None
    return dict(zip(
        ("review_id", "created_at", "report_sha256", "status",
         "decision", "reason", "decided_at"), row
    ))


def save_decision(review_id: str, decision: str, reason: str,
                  expected_report_sha256: str) -> bool:
    """Record a one-time decision only against the exact report digest shown to the owner."""
    safe_reason = sanitize_text(reason)[:2000]
    with _db() as db:
        cur = db.execute(
            "UPDATE review_audit SET decision=?,reason=?,decided_at=? "
            "WHERE review_id=? AND report_sha256=? AND decision IS NULL",
            (decision, safe_reason, datetime.now(timezone.utc).isoformat(),
             review_id, expected_report_sha256),
        )
        return cur.rowcount == 1
