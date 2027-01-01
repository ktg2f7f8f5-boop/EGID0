"""Durable worker queue, lease ownership, retry and human-review tests."""
import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from egid_agents import agent_profiles, delegation, registry, worker, switch


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        os.environ["EGID_AGENT_AUDIT_DB"] = os.path.join(self.temp.name, "worker.sqlite3")
        os.environ["GEMINI_API_KEY"] = "isolated-test-placeholder"
        registry.initialize_registry()
        delegation.initialize_delegation()
        worker.initialize_worker()
        registry.transition_agent("industrial_asset", "testing", "human:test-admin", "Test")
        registry.transition_agent("industrial_asset", "approved", "human:test-admin", "Test passed", "TEST")
        registry.assign_human_manager(
            "industrial_asset", "human:test-manager", "human:test-owner", "Test supervisor"
        )
        registry.transition_agent("industrial_asset", "active", "human:test-admin", "Approved for isolated test", "APPROVAL")
        switch.set_switch(True, "switch-of-the-tests", ["industrial_asset", "brokerage"], "human:test-owner", "Synthetic tests", ["human:test-owner"])
        self.task = delegation.create_task(
            "asset_review", "Worker test task", "Analyze sanitized asset metadata only.",
            "human:test-admin"
        )
        delegation.assign_task(
            self.task["task_id"], "industrial_asset", "human:test-manager", "Approved test assignment"
        )

    def tearDown(self):
        os.environ.pop("EGID_AGENT_AUDIT_DB", None)
        os.environ.pop("GEMINI_API_KEY", None)
        self.temp.cleanup()

    def test_execution_evidence_is_returned_with_checksum_verification(self):
        result = {"summary": "Evidence-backed advisory result", "findings": ["source A", "source B"]}
        raw = json.dumps(result, ensure_ascii=False, sort_keys=True)
        import hashlib
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            db.execute("""INSERT INTO worker_execution_results
                (task_id,attempt,worker_id,result_json,result_sha256,created_at)
                VALUES(?,?,?,?,?,?)""",
                (self.task["task_id"], 1, "worker-test", raw, digest, "2026-12-12T00:00:00+00:00"))
        evidence = worker.execution_results_for_task(self.task["task_id"])
        self.assertEqual(evidence["result_count"], 1)
        self.assertTrue(evidence["results"][0]["integrity_verified"])
        self.assertEqual(evidence["results"][0]["result"], result)

    def test_execution_evidence_flags_checksum_mismatch(self):
        raw = json.dumps({"summary": "changed"}, sort_keys=True)
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            db.execute("""INSERT INTO worker_execution_results
                (task_id,attempt,worker_id,result_json,result_sha256,created_at)
                VALUES(?,?,?,?,?,?)""",
                (self.task["task_id"], 1, "worker-test", raw, "0" * 64, "2026-12-12T00:00:00+00:00"))
        evidence = worker.execution_results_for_task(self.task["task_id"])
        self.assertFalse(evidence["results"][0]["integrity_verified"])

    def test_all_registered_roles_have_bounded_advisory_profiles(self):
        registered = {item["agent_id"] for item in registry.list_agents()}
        self.assertEqual(registered, set(agent_profiles.PROFILES))
        for agent_id in registered:
            profile = agent_profiles.get_agent_profile(agent_id)
            self.assertEqual(profile["tool_access"], "none")
            self.assertFalse(profile["external_actions"])
            self.assertTrue(profile["human_approval_required"])
            self.assertTrue(profile["mission"])
            self.assertTrue(profile["boundaries"])

    def test_worker_health_marks_stale_heartbeat_unhealthy(self):
        worker.heartbeat("stale-worker", "idle", None)
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            db.execute("UPDATE worker_heartbeats SET heartbeat_at=? WHERE worker_id=?",
                       ("2000-01-01T00:00:00+00:00", "stale-worker"))
        status = worker.worker_status()
        stale = next(item for item in status["worker_processes"] if item["worker_id"] == "stale-worker")
        self.assertFalse(stale["healthy"])
        self.assertGreaterEqual(status["heartbeat_stale_after_seconds"], 90)

    def test_claim_is_atomic_and_only_one_worker_owns_lease(self):
        first = worker.claim_task("worker-one")
        second = worker.claim_task("worker-two")
        self.assertEqual(first["task"]["task_id"], self.task["task_id"])
        self.assertIsNone(second)
        self.assertFalse(worker.renew_lease(self.task["task_id"], "wrong-token", "worker-one"))
        self.assertTrue(worker.renew_lease(self.task["task_id"], first["lease_token"], "worker-one"))

    def test_failed_attempt_enters_backoff_then_can_be_reclaimed(self):
        first = worker.claim_task("worker-one")
        failed = worker.fail_claim(first, RuntimeError("provider timeout"), "worker-one")
        self.assertTrue(failed["accepted"])
        self.assertFalse(failed["dead_letter"])
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            db.execute("UPDATE worker_task_leases SET next_attempt_at=0 WHERE task_id=?",
                       (self.task["task_id"],))
        second = worker.claim_task("worker-two")
        self.assertEqual(second["attempt"], 2)
        self.assertTrue(second["reclaimed"])
        self.assertFalse(worker.renew_lease(self.task["task_id"], first["lease_token"], "worker-one"))
        self.assertTrue(worker.renew_lease(self.task["task_id"], second["lease_token"], "worker-two"))

    def test_expired_lease_reclaims_with_new_token(self):
        first = worker.claim_task("worker-one")
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            db.execute("UPDATE worker_task_leases SET lease_expires_at=0 WHERE task_id=?",
                       (self.task["task_id"],))
        self.assertFalse(worker.renew_lease(self.task["task_id"], first["lease_token"], "worker-one"))
        second = worker.claim_task("worker-two")
        self.assertEqual(second["attempt"], 2)
        self.assertNotEqual(first["lease_token"], second["lease_token"])

    def test_four_provider_result_is_saved_and_human_review_remains_pending(self):
        claim = worker.claim_task("worker-one")
        providers = [
            {"provider": name, "model": "test-model", "status": "completed",
             "report": (("x" * 15000) if name == "gemini" else f"{name} evidence-based advisory output"), "error": ""}
            for name in ("gemini", "claude", "grok", "deepseek")
        ]
        result = {"status": "awaiting_admin_review", "providers": providers,
                  "human_review_required": True, "execution_authorized": False}
        with patch.object(worker, "run_four_model_review", return_value=result) as model_call:
            outcome = worker.execute_claim(claim, "worker-one")
        prompt = model_call.call_args.args[0]
        profile = agent_profiles.get_agent_profile("industrial_asset")
        self.assertIn(profile["mission"], prompt)
        self.assertIn(profile["deliverables"], prompt)
        self.assertIn(profile["boundaries"], prompt)
        self.assertEqual(outcome["status"], "awaiting_admin_review")
        task = delegation.get_task(self.task["task_id"])
        self.assertEqual(task["status"], "completed")
        self.assertEqual(task["human_review"]["review_status"], "pending")
        self.assertEqual(task["human_review"]["manager_id"], "human:test-manager")
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            lease = db.execute("SELECT state FROM worker_task_leases WHERE task_id=?",
                               (self.task["task_id"],)).fetchone()
            stored = db.execute("SELECT result_sha256,result_json FROM worker_execution_results WHERE task_id=?",
                                (self.task["task_id"],)).fetchone()
        self.assertEqual(lease[0], "completed")
        self.assertEqual(stored[0], outcome["result_sha256"])
        persisted = json.loads(stored[1])
        gemini = next(item for item in persisted["providers"] if item["provider"] == "gemini")
        self.assertEqual(len(gemini["report"]), 12000)
        self.assertTrue(gemini["report_truncated"])
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE worker_execution_results SET result_json='tampered' WHERE task_id=?",
                           (self.task["task_id"],))
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM worker_execution_results WHERE task_id=?",
                           (self.task["task_id"],))

    def test_stale_worker_cannot_commit_completion_after_lease_changes(self):
        claim = worker.claim_task("worker-one")
        providers = [
            {"provider": name, "model": "test-model", "status": "completed",
             "report": f"{name} advisory output", "error": ""}
            for name in ("gemini", "claude", "grok", "deepseek")
        ]
        result = {"status": "awaiting_admin_review", "providers": providers,
                  "human_review_required": True, "execution_authorized": False}
        original_save = worker._save_result

        def save_then_transfer(task_id, attempt, worker_id, lease_token, payload):
            digest = original_save(task_id, attempt, worker_id, lease_token, payload)
            with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
                db.execute("UPDATE worker_task_leases SET lease_token='new-owner-token' WHERE task_id=?",
                           (task_id,))
            return digest

        with patch.object(worker, "run_four_model_review", return_value=result), \
             patch.object(worker, "_save_result", side_effect=save_then_transfer):
            with self.assertRaises(RuntimeError):
                worker.execute_claim(claim, "worker-one")
        task = delegation.get_task(self.task["task_id"])
        self.assertEqual(task["status"], "in_progress")
        self.assertEqual(task["human_review"]["review_status"], "awaiting_agent_result")
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            lease = db.execute("SELECT state,lease_token FROM worker_task_leases WHERE task_id=?",
                               (self.task["task_id"],)).fetchone()
            saved = db.execute("SELECT COUNT(*) FROM worker_execution_results WHERE task_id=?",
                               (self.task["task_id"],)).fetchone()[0]
        self.assertEqual(lease[0], "leased")
        self.assertEqual(lease[1], "new-owner-token")
        self.assertEqual(saved, 1)

    def test_provider_circuit_breaker_blocks_queue_until_half_open_probe(self):
        for _ in range(worker.CIRCUIT_FAILURE_THRESHOLD):
            worker._record_circuit_failure(RuntimeError("provider pool unavailable"))
        self.assertEqual(worker.worker_status()["circuit_breaker"]["state"], "open")
        self.assertIsNone(worker.claim_task("worker-blocked"))
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            db.execute("""UPDATE worker_circuit_breakers SET open_until=0
                WHERE circuit_id='advisory_provider_pool'""")
        probe = worker.claim_task("worker-probe")
        self.assertIsNotNone(probe)
        self.assertEqual(worker.worker_status()["circuit_breaker"]["state"], "half_open")
        worker._record_circuit_success()
        self.assertEqual(worker.worker_status()["circuit_breaker"]["state"], "closed")

    def test_manager_reassignment_requeues_dead_letter_execution(self):
        registry.transition_agent("brokerage", "testing", "human:test-admin", "Test")
        registry.transition_agent("brokerage", "approved", "human:test-admin", "Test passed", "TEST")
        registry.assign_human_manager(
            "brokerage", "human:test-manager", "human:test-owner", "Test supervisor"
        )
        registry.transition_agent("brokerage", "active", "human:test-admin", "Approved for isolated test", "APPROVAL")
        claim = worker.claim_task("worker-one")
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            db.execute("UPDATE worker_task_leases SET attempt_count=?,retry_count=? WHERE task_id=?",
                       (1, worker.MAX_ATTEMPTS, self.task["task_id"]))
        worker.fail_claim(claim, RuntimeError("worker execution failed"), "worker-one")
        reassigned = delegation.assign_task(
            self.task["task_id"], "brokerage", "human:test-manager",
            "Manager-approved substitution", "industrial_asset"
        )
        self.assertEqual(reassigned["assigned_agent_id"], "brokerage")
        next_claim = worker.claim_task("worker-two")
        self.assertEqual(next_claim["task"]["assigned_agent_id"], "brokerage")
        self.assertEqual(next_claim["attempt"], 2)

    def test_sensitive_task_context_is_quarantined_before_provider_call(self):
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            db.execute("UPDATE delegated_tasks SET description=? WHERE task_id=?",
                       ("Contact the owner at private.person@example.test", self.task["task_id"]))
        queued = delegation.get_task(self.task["task_id"])
        with self.assertRaises(worker.SensitiveTaskContextError):
            worker.validate_task_context(queued)
        with patch.object(worker, "run_four_model_review") as model_call:
            outcome = worker.run_once("worker-sensitive")
        self.assertTrue(outcome["claimed"], outcome)
        self.assertTrue(outcome["failure"]["dead_letter"], outcome)
        model_call.assert_not_called()
        task = delegation.get_task(self.task["task_id"])
        self.assertEqual(task["status"], "failed")
        self.assertEqual(task["human_review"]["review_status"], "pending")
        self.assertNotIn("@example.test", task["description"])
        self.assertEqual(task["title"], "[QUARANTINED: sensitive content removed]")
        self.assertIn("sensitive_context_quarantined",
                      [event["event_type"] for event in task["events"]])
        with self.assertRaises(ValueError):
            delegation.assign_task(self.task["task_id"], "industrial_asset",
                                   "human:test-manager", "Do not reassign quarantined task")

    def test_dead_letter_after_retry_limit_creates_human_failure_review(self):
        claim = worker.claim_task("worker-one")
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            db.execute("UPDATE worker_task_leases SET attempt_count=?,retry_count=? WHERE task_id=?",
                       (1, worker.MAX_ATTEMPTS, self.task["task_id"]))
        failed = worker.fail_claim(claim, RuntimeError("repeated provider outage"), "worker-one")
        self.assertTrue(failed["dead_letter"])
        task = delegation.get_task(self.task["task_id"])
        self.assertEqual(task["status"], "failed")
        self.assertEqual(task["human_review"]["review_status"], "pending")
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            state = db.execute("SELECT state FROM worker_task_leases WHERE task_id=?",
                               (self.task["task_id"],)).fetchone()[0]
        self.assertEqual(state, "dead_letter")


if __name__ == "__main__":
    unittest.main()
