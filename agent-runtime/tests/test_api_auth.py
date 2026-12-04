"""Authentication boundary regression tests; no model-provider calls are made."""
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from egid_agents.api import app


class ApiAuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.env = patch.dict(
            os.environ,
            {
                "EGID_AGENT_API_TOKEN": "agent-test-token-123",
                "EGID_AGENT_ADMIN_TOKEN": "admin-test-token-456",
                "EGID_AGENT_AUDIT_DB": os.path.join(self.tempdir.name, "audit.sqlite3"),
            },
            clear=False,
        )
        self.env.start()
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.env.stop()
        self.tempdir.cleanup()

    def test_agent_token_cannot_read_admin_audit(self):
        response = self.client.get(
            "/v1/agent/reviews/nonexistent/audit",
            headers={"Authorization": "Bearer agent-test-token-123"},
        )
        self.assertEqual(response.status_code, 401)

    def test_admin_token_can_reach_admin_route(self):
        response = self.client.get(
            "/v1/agent/reviews/nonexistent/audit",
            headers={"Authorization": "Bearer admin-test-token-456"},
        )
        self.assertEqual(response.status_code, 404)

    def test_admin_token_cannot_call_agent_review_route(self):
        response = self.client.post(
            "/v1/agent/reviews",
            json={"request": "test", "repository_context": ""},
            headers={"Authorization": "Bearer admin-test-token-456"},
        )
        self.assertEqual(response.status_code, 401)

    def test_identical_agent_and_admin_secrets_fail_closed(self):
        with patch.dict(
            os.environ,
            {
                "EGID_AGENT_API_TOKEN": "same-test-token-789",
                "EGID_AGENT_ADMIN_TOKEN": "same-test-token-789",
            },
        ):
            response = self.client.get(
                "/v1/agent/reviews/nonexistent/audit",
                headers={"Authorization": "Bearer same-test-token-789"},
            )
        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
