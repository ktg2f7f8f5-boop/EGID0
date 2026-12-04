"""SQLite audit persistence and one-decision-only regression tests."""
import os
import tempfile
import unittest
from unittest.mock import patch

from egid_agents.audit import create_review_audit, get_review_audit, save_decision


class AuditDecisionTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.env = patch.dict(
            os.environ,
            {"EGID_AGENT_AUDIT_DB": os.path.join(self.tempdir.name, "audit.sqlite3")},
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tempdir.cleanup()

    def test_audit_metadata_persists_and_only_one_decision_is_accepted(self):
        review_id, digest = create_review_audit({"status": "awaiting_admin_review"})
        self.assertEqual(len(digest), 64)

        self.assertTrue(save_decision(review_id, "approve", "Reviewed by admin"))
        self.assertFalse(save_decision(review_id, "reject", "Second decision must fail"))

        record = get_review_audit(review_id)
        self.assertEqual(record["review_id"], review_id)
        self.assertEqual(record["report_sha256"], digest)
        self.assertEqual(record["decision"], "approve")
        self.assertEqual(record["reason"], "Reviewed by admin")
        self.assertIsNotNone(record["decided_at"])


if __name__ == "__main__":
    unittest.main()
