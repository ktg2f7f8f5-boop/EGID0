"""Tests for attributed, one-time human decisions on model review records."""
import os
import sqlite3
import tempfile
import unittest

from egid_agents import audit


class ReviewAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        os.environ["EGID_AGENT_AUDIT_DB"] = os.path.join(self.temp.name, "audit.sqlite3")

    def tearDown(self):
        os.environ.pop("EGID_AGENT_AUDIT_DB", None)
        self.temp.cleanup()

    def test_decision_is_once_only_and_records_human_principal(self):
        review_id, digest = audit.create_review_audit({"status": "complete", "summary": "test"})
        self.assertTrue(digest)
        self.assertTrue(audit.save_decision(review_id, "approve", "Reviewed evidence", "human:owner@example.test"))
        self.assertFalse(audit.save_decision(review_id, "reject", "Second decision", "human:other@example.test"))
        record = audit.get_review_audit(review_id)
        self.assertEqual(record["decision"], "approve")
        self.assertEqual(record["decided_by"], "human:owner@example.test")
        self.assertTrue(record["decided_at"])

    def test_legacy_review_database_migrates_decided_by_column(self):
        path = os.environ["EGID_AGENT_AUDIT_DB"]
        with sqlite3.connect(path) as db:
            db.execute("""CREATE TABLE review_audit (
                review_id TEXT PRIMARY KEY, created_at TEXT NOT NULL,
                report_sha256 TEXT NOT NULL, status TEXT NOT NULL,
                decision TEXT, reason TEXT, decided_at TEXT
            )""")
            db.execute("INSERT INTO review_audit VALUES('legacy','now','digest','complete',NULL,NULL,NULL)")
        record = audit.get_review_audit("legacy")
        self.assertEqual(record["review_id"], "legacy")
        self.assertIsNone(record["decided_by"])

    def test_decision_requires_human_principal(self):
        review_id, _ = audit.create_review_audit({"status": "complete"})
        with self.assertRaises(ValueError):
            audit.save_decision(review_id, "approve", "Not attributed", "configured_admin")


if __name__ == "__main__":
    unittest.main()
