"""Focused offline tests for the runtime's security boundaries."""
import unittest

from egid_agents.safety import sanitize_obj, sanitize_text


class SanitizationTests(unittest.TestCase):
    def test_credentials_and_contact_identifiers_are_redacted(self):
        samples = [
            "AIza" + "A" * 30,
            "sk-ant-" + "b" * 30,
            "ghp_" + "c" * 30,
            "Bearer " + "d" * 30,
            "person@example.com",
            "+1 (212) 555-0199",
        ]
        cleaned = sanitize_text(" | ".join(samples))
        for sample in samples:
            self.assertNotIn(sample, cleaned)

    def test_recursive_sanitization_preserves_shape_and_non_text(self):
        result = sanitize_obj({"items": ["contact a@example.com", {"count": 3}], "enabled": True})
        self.assertEqual(result["items"][1]["count"], 3)
        self.assertTrue(result["enabled"])
        self.assertNotIn("a@example.com", result["items"][0])
        sanitized = sanitize_obj({"contact@example.com": "value"})
        self.assertIn("[REDACTED]", next(iter(sanitized)))


class AuditBindingTests(unittest.TestCase):
    def test_decision_requires_the_exact_report_digest_and_is_one_time(self):
        import os
        import tempfile
        from unittest.mock import patch
        from egid_agents.audit import create_review_audit, get_review_audit, save_decision

        with tempfile.TemporaryDirectory() as folder:
            db_path = str(__import__("pathlib").Path(folder) / "audit.sqlite3")
            with patch.dict(os.environ, {"EGID_AGENT_AUDIT_DB": db_path}):
                review_id, digest = create_review_audit({"status": "awaiting_admin_review", "findings": []})
                self.assertEqual(len(digest), 64)
                self.assertFalse(save_decision(review_id, "approve", "reviewed", "0" * 64))
                self.assertIsNone(get_review_audit(review_id)["decision"])
                self.assertTrue(save_decision(review_id, "approve", "reviewed", digest))
                self.assertFalse(save_decision(review_id, "reject", "second decision", digest))
                self.assertEqual(get_review_audit(review_id)["decision"], "approve")


class RepositoryBoundaryTests(unittest.TestCase):
    def test_repository_reader_rejects_data_paths_and_untrusted_blob_hosts(self):
        from egid_agents.github_reader import _is_expected_blob_url, _safe_path

        self.assertTrue(_safe_path("src/egid_agents/api.py"))
        self.assertFalse(_safe_path("data/customers.json"))
        self.assertFalse(_safe_path("uploads/private.py"))
        self.assertFalse(_safe_path("../src/api.py"))
        self.assertTrue(_is_expected_blob_url(
            "https://api.github.com/repos/ktg2f7f8f5-boop/EGID0/git/blobs/abc"
        ))
        self.assertFalse(_is_expected_blob_url("https://evil.example/repos/EGID0/git/blobs/abc"))


if __name__ == "__main__":
    unittest.main()
