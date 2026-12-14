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

from egid_agents.api import require_human_admin, health, get_delegated_tasks, get_delegated_task, get_task_performance_report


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

    def _headers(self, query=b"", body=b"", method="POST", path=None):
        target = (path or self.path) + (("?" + query.decode("ascii")) if query else "")
        digest = hashlib.sha256(body).hexdigest()
        message = f"{self.timestamp}:{self.nonce}:{self.principal}:{method}:{target}:{digest}"
        return hmac.new(
            os.environ["EGID_TRUSTED_PROXY_SECRET"].encode(),
            message.encode(), hashlib.sha256
        ).hexdigest()

    async def _verify(self, signature=None, timestamp=None, nonce=None, query=b"", body=b"", method="POST", path=None):
        request_path = path or self.path
        async def receive_body():
            return body
        request = SimpleNamespace(
            method=method,
            url=SimpleNamespace(path=request_path),
            scope={"raw_path": request_path.encode("ascii"), "query_string": query},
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

    async def test_http_method_is_bound_to_human_assertion(self):
        signature = self._headers(method="GET")
        with self.assertRaises(HTTPException) as caught:
            await self._verify(signature=signature, method="POST")
        self.assertEqual(caught.exception.status_code, 401)

    async def test_path_is_bound_to_human_assertion(self):
        signature = self._headers(path=self.path + "/unexpected")
        with self.assertRaises(HTTPException) as caught:
            await self._verify(signature=signature)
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


class DelegatedTaskVisibilityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        os.environ["EGID_AGENT_OWNER_PRINCIPALS"] = "human:egid-owner"
        os.environ["EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS"] = "human:ops-admin"
        self.assigned = {
            "task_id": "task-assigned",
            "human_review": {
                "manager_id": "human:manager-one",
                "backup_manager_id": "human:manager-two",
            },
        }
        self.other = {
            "task_id": "task-other",
            "human_review": {
                "manager_id": "human:manager-three",
                "backup_manager_id": "human:manager-four",
            },
        }

    def tearDown(self):
        for key in ("EGID_AGENT_OWNER_PRINCIPALS", "EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS"):
            os.environ.pop(key, None)

    async def test_manager_task_list_is_scoped_to_assigned_reviews(self):
        with patch("egid_agents.api.list_tasks", return_value=[self.assigned, self.other]):
            with patch("egid_agents.api.worker_status", return_value={"worker_enabled": False}):
                result = await get_delegated_tasks(reviewer="human:manager-one")
        self.assertEqual([x["task_id"] for x in result["tasks"]], ["task-assigned"])
        self.assertEqual(result["view_scope"], "assigned_tasks_only")

    async def test_unassigned_manager_cannot_read_task_detail(self):
        with patch("egid_agents.api.get_task", return_value=self.other):
            with self.assertRaises(HTTPException) as caught:
                await get_delegated_task("task-other", "human:manager-one")
        self.assertEqual(caught.exception.status_code, 403)

    async def test_backup_manager_can_read_assigned_task_detail(self):
        with patch("egid_agents.api.get_task", return_value=self.assigned):
            with patch("egid_agents.api.worker_status", return_value={"worker_enabled": False}):
                result = await get_delegated_task("task-assigned", "human:manager-two")
        self.assertEqual(result["task"]["task_id"], "task-assigned")

    async def test_owner_can_read_any_task(self):
        with patch("egid_agents.api.get_task", return_value=self.other):
            with patch("egid_agents.api.worker_status", return_value={"worker_enabled": False}):
                result = await get_delegated_task("task-other", "human:egid-owner")
        self.assertEqual(result["task"]["task_id"], "task-other")

    async def test_assigned_manager_can_read_execution_evidence(self):
        from egid_agents.api import get_task_execution_results
        evidence = {"task_id": "task-assigned", "results": [{"integrity_verified": True}]}
        with patch("egid_agents.api.get_task", return_value=self.assigned):
            with patch("egid_agents.api.execution_results_for_task", return_value=evidence):
                result = await get_task_execution_results("task-assigned", "human:manager-one")
        self.assertEqual(result["results"], evidence["results"])
        self.assertTrue(result["human_review_required"])
        self.assertFalse(result["external_actions_enabled"])

    async def test_unassigned_manager_cannot_read_execution_evidence(self):
        from egid_agents.api import get_task_execution_results
        with patch("egid_agents.api.get_task", return_value=self.other):
            with patch("egid_agents.api.execution_results_for_task") as evidence:
                with self.assertRaises(HTTPException) as caught:
                    await get_task_execution_results("task-other", "human:manager-one")
        self.assertEqual(caught.exception.status_code, 403)
        evidence.assert_not_called()

    async def test_manager_cannot_read_cross_agent_performance_report(self):
        with patch("egid_agents.api.task_performance_report") as report:
            with self.assertRaises(HTTPException) as caught:
                await get_task_performance_report(reviewer="human:manager-one")
        self.assertEqual(caught.exception.status_code, 403)
        report.assert_not_called()

    async def test_oversight_can_read_cross_agent_performance_report(self):
        with patch("egid_agents.api.task_performance_report", return_value={"tasks": 2}) as report:
            result = await get_task_performance_report(reviewer="human:ops-admin")
        self.assertEqual(result["tasks"], 2)
        report.assert_called_once()


class HumanReviewQueueScopeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        os.environ["EGID_AGENT_OWNER_PRINCIPALS"] = "human:egid-owner"
        os.environ["EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS"] = "human:ops-admin"

    def tearDown(self):
        os.environ.pop("EGID_AGENT_OWNER_PRINCIPALS", None)
        os.environ.pop("EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS", None)

    async def test_manager_queue_is_limited_to_assigned_reviews(self):
        from egid_agents.api import get_human_review_queue
        with patch("egid_agents.api.list_human_review_queue",
                   return_value=[{"task_id": "assigned-task"}]) as queue:
            result = await get_human_review_queue(limit=25, reviewer="human:assigned-manager")
        queue.assert_called_once_with(25, "human:assigned-manager", False)
        self.assertEqual(result["view_scope"], "assigned_reviews_only")
        self.assertTrue(result["review_required"])
        self.assertFalse(result["automated_approval"])

    async def test_owner_and_oversight_can_read_all_reviews(self):
        from egid_agents.api import get_human_review_queue
        for principal in ("human:egid-owner", "human:ops-admin"):
            with patch("egid_agents.api.list_human_review_queue",
                       return_value=[{"task_id": "any-task"}]) as queue:
                result = await get_human_review_queue(limit=50, reviewer=principal)
            queue.assert_called_once_with(50, principal, True)
            self.assertEqual(result["view_scope"], "all_reviews")
            self.assertFalse(result["automated_approval"])

class HumanMutationAuthorizationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        os.environ["EGID_AGENT_OWNER_PRINCIPALS"] = "human:egid-owner"
        os.environ["EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS"] = "human:ops-admin"
        self.supervision = {
            "agent_id": "seo_intelligence",
            "manager_id": "human:assigned-manager",
            "backup_manager_id": "human:backup-manager",
        }
        self.task = {
            "task_id": "task-assigned",
            "human_review": {
                "manager_id": "human:assigned-manager",
                "backup_manager_id": "human:backup-manager",
            },
        }

    def tearDown(self):
        os.environ.pop("EGID_AGENT_OWNER_PRINCIPALS", None)
        os.environ.pop("EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS", None)

    async def test_unassigned_human_cannot_change_agent_lifecycle(self):
        from egid_agents.api import update_agent_lifecycle, AgentLifecycleRequest
        payload = AgentLifecycleRequest(status="paused", reason="Pause requested")
        with patch("egid_agents.api.get_agent_supervision", return_value=self.supervision):
            with self.assertRaises(HTTPException) as caught:
                await update_agent_lifecycle("seo_intelligence", payload, "human:unassigned")
        self.assertEqual(caught.exception.status_code, 403)

    async def test_assigned_manager_can_change_own_agent_lifecycle(self):
        from egid_agents.api import update_agent_lifecycle, AgentLifecycleRequest
        payload = AgentLifecycleRequest(status="paused", reason="Pause requested")
        with patch("egid_agents.api.get_agent_supervision", return_value=self.supervision):
            with patch("egid_agents.api.transition_agent", return_value={"to_status": "paused"}) as transition:
                result = await update_agent_lifecycle("seo_intelligence", payload, "human:assigned-manager")
        transition.assert_called_once()
        self.assertEqual(result["event"]["to_status"], "paused")

    async def test_only_owner_or_oversight_can_reassign_agent_manager(self):
        from egid_agents.api import set_agent_human_manager, AgentManagerAssignmentRequest
        payload = AgentManagerAssignmentRequest(
            manager_id="human:new-manager", reason="Reassign supervision"
        )
        with self.assertRaises(HTTPException) as caught:
            await set_agent_human_manager("seo_intelligence", payload, "human:assigned-manager")
        self.assertEqual(caught.exception.status_code, 403)

    async def test_unassigned_human_cannot_change_task_status(self):
        from egid_agents.api import update_delegated_task_status, TaskStatusRequest
        payload = TaskStatusRequest(status="needs_human_review", reason="Status update")
        with patch("egid_agents.api.get_task", return_value=self.task):
            with self.assertRaises(HTTPException) as caught:
                await update_delegated_task_status("task-assigned", payload, "human:unassigned")
        self.assertEqual(caught.exception.status_code, 403)

    async def test_assigned_backup_manager_can_change_task_status(self):
        from egid_agents.api import update_delegated_task_status, TaskStatusRequest
        payload = TaskStatusRequest(status="needs_human_review", reason="Return to review")
        with patch("egid_agents.api.get_task", return_value=self.task):
            with patch("egid_agents.api.update_task_status", return_value={"task_id": "task-assigned"}) as update:
                result = await update_delegated_task_status("task-assigned", payload, "human:backup-manager")
        update.assert_called_once()
        self.assertEqual(result["task"]["task_id"], "task-assigned")




class DelegatedTaskCreationApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_idempotency_conflict_is_returned_as_http_409(self):
        from egid_agents.api import TaskCreateRequest, register_delegated_task
        from egid_agents.delegation import IdempotencyConflictError
        payload = TaskCreateRequest(
            task_type="market_research",
            title="Industrial market scan",
            description="Review current industrial demand.",
            idempotency_key="stable-request-key-2026",
        )
        with patch("egid_agents.api.create_task",
                   side_effect=IdempotencyConflictError("Idempotency key conflict.")) as create:
            with self.assertRaises(HTTPException) as caught:
                await register_delegated_task(payload, "human:manager@example.test")
        self.assertEqual(caught.exception.status_code, 409)
        self.assertIn("Idempotency key conflict", caught.exception.detail)
        create.assert_called_once_with(
            "market_research", "Industrial market scan",
            "Review current industrial demand.",
            "human:manager@example.test", "", "stable-request-key-2026"
        )

    async def test_task_creation_api_marks_task_queued_without_dispatch(self):
        from egid_agents.api import TaskCreateRequest, register_delegated_task
        task = {"task_id": "task-123", "status": "queued"}
        payload = TaskCreateRequest(
            task_type="market_research",
            title="Industrial market scan",
            description="Review current industrial demand.",
            idempotency_key="stable-request-key-2027",
        )
        with patch("egid_agents.api.create_task", return_value=task) as create:
            result = await register_delegated_task(payload, "human:manager@example.test")
        create.assert_called_once()
        self.assertEqual(result["task"], task)
        self.assertEqual(result["task_state"], "queued_for_human_assignment")
        self.assertEqual(result["worker_dispatch"], "not_dispatched")
