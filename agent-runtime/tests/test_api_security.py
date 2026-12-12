"""Tests for signed, replay-resistant human identity assertions from Frappe."""
import hashlib
import hmac
import os
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from egid_agents.api import require_human_admin, health


class HumanProxyIdentityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        os.environ["EGID_AGENT_AUDIT_DB"] = os.path.join(self.temp.name, "audit.sqlite3")
        os.environ["EGID_AGENT_ADMIN_TOKEN"] = "test-admin-token"
        os.environ["EGID_TRUSTED_PROXY_SECRET"] = "test-proxy-secret-with-sufficient-entropy"
        self.principal = "human:manager@example.test"
        self.timestamp = str(int(time.time()))
        self.nonce = "test-nonce-value-long-enough-123456"
        self.path = "/v1/ops/agents/seo_intelligence/supervision"

    def tearDown(self):
        for key in ("EGID_AGENT_AUDIT_DB", "EGID_AGENT_ADMIN_TOKEN", "EGID_TRUSTED_PROXY_SECRET"):
            os.environ.pop(key, None)
        self.temp.cleanup()

    def _headers(self, query=b"", body=b""):
        target = self.path + (("?" + query.decode("ascii")) if query else "")
        digest = hashlib.sha256(body).hexdigest()
        message = f"{self.timestamp}:{self.nonce}:{self.principal}:POST:{target}:{digest}"
        return hmac.new(
            os.environ["EGID_TRUSTED_PROXY_SECRET"].encode(),
            message.encode(), hashlib.sha256
        ).hexdigest()

    async def _verify(self, signature=None, timestamp=None, nonce=None, query=b"", body=b""):
        async def receive_body():
            return body
        request = SimpleNamespace(
            method="POST",
            url=SimpleNamespace(path=self.path),
            scope={"raw_path": self.path.encode("ascii"), "query_string": query},
            body=receive_body,
        )
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer", credentials="test-admin-token"
        )
        return await require_human_admin(
            request=request,
            credentials=credentials,
            principal=self.principal,
            timestamp=timestamp or self.timestamp,
            signature=signature if signature is not None else (
                self._headers(query=query, body=body) if os.getenv("EGID_TRUSTED_PROXY_SECRET") else ""
            ),
            nonce=nonce or self.nonce,
        )

    async def test_signed_human_identity_is_accepted_once(self):
        self.assertEqual(await self._verify(), self.principal)
        with self.assertRaises(HTTPException) as caught:
            await self._verify()
        self.assertEqual(caught.exception.status_code, 401)

    async def test_query_string_is_bound_to_human_assertion(self):
        signature = self._headers(query=b"scope=assigned")
        with self.assertRaises(HTTPException) as caught:
            await self._verify(signature=signature, query=b"scope=all")
        self.assertEqual(caught.exception.status_code, 401)

    async def test_request_body_is_bound_to_human_assertion(self):
        signature = self._headers(body=b'{"decision":"confirm"}')
        with self.assertRaises(HTTPException) as caught:
            await self._verify(signature=signature, body=b'{"decision":"escalate"}')
        self.assertEqual(caught.exception.status_code, 401)

    async def test_invalid_signature_is_rejected(self):
        with self.assertRaises(HTTPException) as caught:
            await self._verify(signature="0" * 64)
        self.assertEqual(caught.exception.status_code, 401)

    async def test_expired_assertion_is_rejected(self):
        expired = str(int(time.time()) - 180)
        with self.assertRaises(HTTPException) as caught:
            await self._verify(timestamp=expired)
        self.assertEqual(caught.exception.status_code, 401)

    async def test_health_reports_storage_and_blocks_worker_without_provider(self):
        readiness = {name: {"configured": False} for name in ("gemini", "claude", "grok", "deepseek")}
        with patch("egid_agents.api.provider_readiness", return_value=readiness), \
             patch("egid_agents.api.worker_status", return_value={"worker_enabled": True}):
            result = await health()
        self.assertEqual(result["storage"], "ready")
        self.assertEqual(result["status"], "degraded")
        self.assertFalse(result["worker_ready"])
        self.assertTrue(result["human_review_required"])
        self.assertFalse(result["external_actions_enabled"])

    async def test_health_fails_closed_when_runtime_storage_is_unavailable(self):
        with patch("egid_agents.api.provider_readiness", return_value={}), \
             patch("egid_agents.api.worker_status", side_effect=OSError("storage unavailable")):
            with self.assertRaises(HTTPException) as caught:
                await health()
        self.assertEqual(caught.exception.status_code, 503)

    async def test_missing_proxy_secret_fails_closed(self):
        os.environ.pop("EGID_TRUSTED_PROXY_SECRET")
        with self.assertRaises(HTTPException) as caught:
            await self._verify()
        self.assertEqual(caught.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()


class AgentSupervisionScopeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        os.environ["EGID_AGENT_OWNER_PRINCIPALS"] = "human:egid-owner"
        os.environ["EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS"] = "human:ops-admin"
        self.assignment = {
            "agent_id": "seo_intelligence",
            "manager_id": "human:assigned-manager",
            "backup_manager_id": "human:backup-manager",
        }

    def tearDown(self):
        os.environ.pop("EGID_AGENT_OWNER_PRINCIPALS", None)
        os.environ.pop("EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS", None)

    async def test_unrelated_operations_user_cannot_read_manager_assignment(self):
        from egid_agents.api import get_one_agent_supervision
        with patch("egid_agents.api.get_agent_supervision", return_value=self.assignment):
            with self.assertRaises(HTTPException) as caught:
                await get_one_agent_supervision("seo_intelligence", "human:other-supervisor")
        self.assertEqual(caught.exception.status_code, 403)

    async def test_assigned_backup_manager_can_read_supervision(self):
        from egid_agents.api import get_one_agent_supervision
        with patch("egid_agents.api.get_agent_supervision", return_value=self.assignment):
            result = await get_one_agent_supervision("seo_intelligence", "human:backup-manager")
        self.assertEqual(result["supervision"]["agent_id"], "seo_intelligence")

    async def test_unrelated_operations_user_cannot_read_supervision_history(self):
        from egid_agents.api import get_agent_supervision_history
        with patch("egid_agents.api.get_agent_supervision", return_value=self.assignment):
            with self.assertRaises(HTTPException) as caught:
                await get_agent_supervision_history("seo_intelligence", "human:other-supervisor")
        self.assertEqual(caught.exception.status_code, 403)

    async def test_configured_owner_can_read_supervision_history(self):
        from egid_agents.api import get_agent_supervision_history
        with patch("egid_agents.api.get_agent_supervision", return_value=self.assignment):
            with patch("egid_agents.api.human_supervision_history", return_value=[{"reason": "approved"}]):
                result = await get_agent_supervision_history("seo_intelligence", "human:egid-owner")
        self.assertEqual(result["events"][0]["reason"], "approved")
