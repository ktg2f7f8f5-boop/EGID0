"""Thirteen mocked acceptance checks for the EGID0 advisory runtime.

All provider work is mocked: this suite never spends API credits or contacts vendors.
"""
import asyncio
import os
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from egid_agents import crew
from egid_agents.api import app
from egid_agents.flow import MAX_REPOSITORY_CONTEXT_CHARS
from egid_agents.github_reader import MAX_TOTAL_CHARS, discover_repository
from egid_agents.audit import create_review_audit, get_review_audit, save_decision


class EGID0AcceptanceTests(unittest.TestCase):
    def test_01_exactly_four_independent_providers_are_registered(self):
        self.assertEqual(set(crew.PROVIDERS), {"gemini", "claude", "grok", "deepseek"})

    def test_02_readiness_reports_configuration_without_exposing_keys(self):
        env = {
            "GEMINI_API_KEY": "mock-gemini",
            "ANTHROPIC_API_KEY": "mock-claude",
            "XAI_API_KEY": "mock-xai",
            "DEEPSEEK_API_KEY": "mock-deepseek",
        }
        with patch.dict(os.environ, env, clear=False):
            readiness = crew.provider_readiness()
        self.assertTrue(all(item["configured"] for item in readiness.values()))
        self.assertNotIn("key", repr(readiness).lower())
        self.assertEqual(set(readiness), set(crew.PROVIDERS))

    def test_03_all_four_reviews_run_concurrently(self):
        active = 0
        peak = 0
        lock = threading.Lock()

        def fake_review(provider, request, context):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            time.sleep(0.04)
            with lock:
                active -= 1
            return {"provider": provider, "model": "mock", "status": "completed",
                    "report": "independent mock report", "error": ""}

        with patch.object(crew, "_review", side_effect=fake_review):
            result = crew.run_four_model_review("acceptance", "safe context")
        self.assertGreater(peak, 1)
        self.assertEqual(result["status"], "awaiting_admin_review")

    def test_04_four_successful_models_remain_separate(self):
        def fake_review(provider, request, context):
            return {"provider": provider, "model": "mock", "status": "completed",
                    "report": f"{provider} report", "error": ""}
        with patch.object(crew, "_review", side_effect=fake_review):
            result = crew.run_four_model_review("review")
        self.assertEqual([x["provider"] for x in result["providers"]], list(crew.PROVIDERS))
        self.assertEqual(len({x["report"] for x in result["providers"]}), 4)

    def test_05_one_provider_failure_does_not_cancel_other_reviews(self):
        def fake_review(provider, request, context):
            status = "failed" if provider == "grok" else "completed"
            return {"provider": provider, "model": "mock", "status": status,
                    "report": "" if status == "failed" else f"{provider} report",
                    "error": "TimeoutError" if status == "failed" else ""}
        with patch.object(crew, "_review", side_effect=fake_review):
            result = crew.run_four_model_review("review")
        self.assertEqual(result["status"], "partial_review")
        self.assertEqual(sum(x["status"] == "completed" for x in result["providers"]), 3)
        self.assertEqual(next(x for x in result["providers"] if x["provider"] == "grok")["status"], "failed")

    def test_06_total_provider_failure_is_reported_as_unavailable(self):
        def fake_review(provider, request, context):
            return {"provider": provider, "model": "mock", "status": "failed",
                    "report": "", "error": "ConnectionError"}
        with patch.object(crew, "_review", side_effect=fake_review):
            result = crew.run_four_model_review("review")
        self.assertEqual(result["status"], "review_unavailable")

    def test_07_no_majority_vote_or_automatic_consensus_is_declared(self):
        with patch.object(crew, "_review", side_effect=lambda p, r, c: {
            "provider": p, "model": "mock", "status": "completed",
            "report": "different opinion", "error": ""
        }):
            result = crew.run_four_model_review("review")
        self.assertEqual(result["policy"], "independent_reviews_no_vote_no_automatic_consensus")

    def test_08_model_output_never_authorizes_execution(self):
        with patch.object(crew, "_review", side_effect=lambda p, r, c: {
            "provider": p, "model": "mock", "status": "completed",
            "report": "proposal only", "error": ""
        }):
            result = crew.run_four_model_review("review")
        self.assertTrue(result["human_review_required"])
        self.assertFalse(result["execution_authorized"])

    def test_09_flow_and_github_reader_share_the_30k_context_limit(self):
        self.assertEqual(MAX_REPOSITORY_CONTEXT_CHARS, 30000)
        self.assertEqual(MAX_TOTAL_CHARS, 30000)
        self.assertEqual(MAX_REPOSITORY_CONTEXT_CHARS, MAX_TOTAL_CHARS)

    def test_10_egid1_is_rejected_before_any_github_request(self):
        with self.assertRaises(ValueError):
            asyncio.run(discover_repository("EGID1"))

    def test_11_unapproved_github_refs_are_rejected(self):
        with self.assertRaises(ValueError):
            asyncio.run(discover_repository("feature/unapproved"))

    def test_12_api_and_admin_credentials_are_separate_and_fail_closed_if_equal(self):
        tempdir = tempfile.TemporaryDirectory()
        try:
            env = {
                "EGID_AGENT_API_TOKEN": "agent-acceptance-token",
                "EGID_AGENT_ADMIN_TOKEN": "admin-acceptance-token",
                "EGID_AGENT_AUDIT_DB": os.path.join(tempdir.name, "audit.sqlite3"),
            }
            with patch.dict(os.environ, env, clear=False), TestClient(app) as client:
                agent_on_admin = client.get(
                    "/v1/agent/reviews/missing/audit",
                    headers={"Authorization": "Bearer agent-acceptance-token"},
                )
                admin_on_agent = client.post(
                    "/v1/agent/reviews",
                    json={"request": "test"},
                    headers={"Authorization": "Bearer admin-acceptance-token"},
                )
                self.assertEqual(agent_on_admin.status_code, 401)
                self.assertEqual(admin_on_agent.status_code, 401)
                with patch.dict(os.environ, {
                    "EGID_AGENT_API_TOKEN": "same-acceptance-token",
                    "EGID_AGENT_ADMIN_TOKEN": "same-acceptance-token",
                }):
                    collision = client.get(
                        "/v1/agent/reviews/missing/audit",
                        headers={"Authorization": "Bearer same-acceptance-token"},
                    )
                self.assertEqual(collision.status_code, 503)
        finally:
            tempdir.cleanup()

    def test_13_audit_persists_one_human_decision_only(self):
        tempdir = tempfile.TemporaryDirectory()
        try:
            with patch.dict(os.environ, {
                "EGID_AGENT_AUDIT_DB": os.path.join(tempdir.name, "audit.sqlite3")
            }):
                review_id, digest = create_review_audit({"status": "awaiting_admin_review"})
                self.assertEqual(len(digest), 64)
                self.assertTrue(save_decision(review_id, "approve", "Owner reviewed proposal"))
                self.assertFalse(save_decision(review_id, "reject", "Second decision"))
                record = get_review_audit(review_id)
                self.assertEqual(record["decision"], "approve")
                self.assertEqual(record["report_sha256"], digest)
        finally:
            tempdir.cleanup()


if __name__ == "__main__":
    unittest.main()
