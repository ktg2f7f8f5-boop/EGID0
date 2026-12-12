"""Tests for role learning metadata, task eligibility and audited substitution."""
import os
import sqlite3
import tempfile
import unittest

from egid_agents import delegation, registry


class DelegationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        os.environ["EGID_AGENT_AUDIT_DB"] = os.path.join(self.temp.name, "audit.sqlite3")
        registry.initialize_registry()
        delegation.initialize_delegation()

    def tearDown(self):
        os.environ.pop("EGID_AGENT_AUDIT_DB", None)
        self.temp.cleanup()

    def _activate(self, agent_id):
        registry.transition_agent(agent_id, "testing", "human:test-manager", "Start isolated tests")
        registry.transition_agent(agent_id, "approved", "human:test-manager", "Contract tests passed", "TEST-1")
        registry.assign_human_manager(
            agent_id, "human:test-manager", "human:test-owner",
            "Assign isolated test supervisor"
        )
        registry.transition_agent(agent_id, "active", "human:test-manager", "Human-approved test activation", "APPROVAL-1")

    def test_task_creation_is_idempotent_for_same_request(self):
        first = delegation.create_task(
            "asset_review", "Idempotent task", "Same bounded request",
            "human:test-manager", idempotency_key="request-key-0001"
        )
        second = delegation.create_task(
            "asset_review", "Idempotent task", "Same bounded request",
            "human:test-manager", idempotency_key="request-key-0001"
        )
        self.assertEqual(first["task_id"], second["task_id"])
        with self.assertRaises(ValueError):
            delegation.create_task(
                "asset_review", "Different task", "Changed payload",
                "human:test-manager", idempotency_key="request-key-0001"
            )

    def test_legacy_task_database_migrates_idempotency_column(self):
        legacy_path = os.path.join(self.temp.name, "legacy.sqlite3")
        previous = os.environ["EGID_AGENT_AUDIT_DB"]
        try:
            os.environ["EGID_AGENT_AUDIT_DB"] = legacy_path
            with sqlite3.connect(legacy_path) as db:
                db.execute("""CREATE TABLE delegated_tasks (
                    task_id TEXT PRIMARY KEY, task_type TEXT NOT NULL, title TEXT NOT NULL,
                    description TEXT NOT NULL, requested_by TEXT NOT NULL,
                    original_agent_id TEXT, assigned_agent_id TEXT, substitute_for_agent_id TEXT,
                    status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                    result_summary TEXT NOT NULL DEFAULT ''
                )""")
            delegation.initialize_delegation()
            with sqlite3.connect(legacy_path) as db:
                columns = {row[1] for row in db.execute("PRAGMA table_info(delegated_tasks)")}
            self.assertIn("idempotency_key", columns)
        finally:
            os.environ["EGID_AGENT_AUDIT_DB"] = previous

    def test_agent_cannot_create_tasks_as_a_human_requester(self):
        with self.assertRaises(ValueError):
            delegation.create_task("workflow_triage", "Agent-created task",
                                   "Attempted self-directed work", "industrial_asset")

    def test_role_catalog_exposes_team_functions_without_self_grant(self):
        catalog = delegation.role_catalog()
        self.assertEqual(len(catalog), 17)
        self.assertTrue(all(x["self_grant_allowed"] is False for x in catalog))
        self.assertIn("market_research", next(x for x in catalog
                      if x["agent_id"] == "research_growth_intelligence")["capabilities"])

    def test_cross_agent_substitution_is_audited(self):
        self._activate("industrial_asset")
        self._activate("brokerage")
        task = delegation.create_task("asset_review", "Review asset data", "Check completeness", "human:test-manager",
                                      preferred_agent_id="industrial_asset")
        delegation.assign_task(task["task_id"], "industrial_asset", "human:test-manager", "Primary assignment")
        delegation.update_task_status(task["task_id"], "failed", "industrial_asset", "Worker unavailable")
        candidates = delegation.eligible_agents("asset_review", exclude_agent_id="industrial_asset")
        self.assertIn("brokerage", {x["agent_id"] for x in candidates})
        reassigned = delegation.assign_task(task["task_id"], "brokerage", "human:test-manager",
                                            "Cover primary agent outage",
                                            substitute_for_agent_id="industrial_asset")
        self.assertEqual(reassigned["assigned_agent_id"], "brokerage")
        self.assertEqual(reassigned["substitute_for_agent_id"], "industrial_asset")
        self.assertEqual(reassigned["status"], "assigned")
        self.assertEqual(reassigned["events"][-1]["event_type"], "assigned")
        self.assertEqual(reassigned["events"][-1]["to_agent_id"], "brokerage")
        another = delegation.create_task("asset_review", "Second asset", "Review", "human:test-manager",
                                          preferred_agent_id="industrial_asset")
        delegation.assign_task(another["task_id"], "industrial_asset", "human:test-manager", "Primary")
        delegation.update_task_status(another["task_id"], "failed", "industrial_asset", "Unavailable")
        with self.assertRaises(ValueError):
            delegation.assign_task(another["task_id"], "brokerage", "human:test-manager",
                                   "Incorrect substitution attribution",
                                   substitute_for_agent_id="seo_intelligence")

    def test_only_task_manager_or_owner_can_assign_or_substitute(self):
        self._activate("industrial_asset")
        task = delegation.create_task("asset_review", "Manager controlled assignment",
                                      "Sanitized asset data", "human:test-manager")
        with self.assertRaises(PermissionError):
            delegation.assign_task(task["task_id"], "industrial_asset", "human:other-manager",
                                   "Unauthorized assignment")
        assigned = delegation.assign_task(task["task_id"], "industrial_asset",
                                          "human:test-manager", "Assigned by direct manager")
        self.assertEqual(assigned["assigned_agent_id"], "industrial_asset")

    def test_draft_or_incompatible_agent_cannot_receive_task(self):
        task = delegation.create_task("market_research", "Market brief", "Public sources only", "human:test-manager")
        with self.assertRaises(ValueError):
            delegation.assign_task(task["task_id"], "market_competitor_intelligence", "human:test-manager", "Try draft")
        self._activate("industrial_asset")
        with self.assertRaises(ValueError):
            delegation.assign_task(task["task_id"], "industrial_asset", "human:test-manager", "Wrong skill")

    def test_performance_report_attributes_results_to_actual_executor(self):
        self._activate("industrial_asset")
        self._activate("brokerage")
        task = delegation.create_task("asset_review", "Asset review", "Review", "human:test-manager",
                                      preferred_agent_id="industrial_asset")
        delegation.assign_task(task["task_id"], "industrial_asset", "human:test-manager", "Primary")
        delegation.update_task_status(task["task_id"], "failed", "industrial_asset", "Agent outage")
        delegation.assign_task(task["task_id"], "brokerage", "human:test-manager", "Substitution",
                               substitute_for_agent_id="industrial_asset")
        delegation.update_task_status(task["task_id"], "in_progress", "brokerage", "Started")
        delegation.update_task_status(task["task_id"], "completed", "brokerage", "Finished",
                                       "Review complete")
        report = delegation.task_performance_report()
        by_id = {x["agent_id"]: x for x in report["agent_metrics"]}
        self.assertEqual(by_id["industrial_asset"]["failed"], 1)
        self.assertEqual(by_id["brokerage"]["completed"], 1)
        self.assertEqual(by_id["brokerage"]["substitutions"], 1)
        self.assertEqual(report["totals"]["substitutions"], 1)

    def test_completed_task_requires_assigned_manager_confirmation(self):
        self._activate("industrial_asset")
        task = delegation.create_task("asset_review", "Manager review", "Verify output", "human:test-manager",
                                      preferred_agent_id="industrial_asset")
        delegation.assign_task(task["task_id"], "industrial_asset", "human:test-manager", "Assigned for review")
        delegation.update_task_status(task["task_id"], "in_progress", "industrial_asset", "Started")
        completed = delegation.update_task_status(task["task_id"], "completed", "industrial_asset",
                                                   "Finished", "Evidence-backed result")
        self.assertEqual(completed["human_review"]["review_status"], "pending")
        self.assertEqual(completed["human_review"]["manager_id"], "human:test-manager")
        queue = delegation.list_human_review_queue(reviewer_id="human:test-manager")
        self.assertEqual([x["task_id"] for x in queue], [task["task_id"]])
        self.assertEqual(delegation.list_human_review_queue(reviewer_id="human:other-manager"), [])
        with self.assertRaises(PermissionError):
            delegation.review_task(task["task_id"], "human:other-manager", "confirm", "Not assigned")
        reviewed = delegation.review_task(task["task_id"], "human:test-manager",
                                           "confirm", "Output and evidence verified")
        self.assertEqual(reviewed["human_review"]["review_status"], "confirmed")
        self.assertEqual(reviewed["human_review"]["reviewer_id"], "human:test-manager")
        review_events = [event for event in reviewed["events"] if event["event_type"] == "human_review_confirmed"]
        self.assertEqual(len(review_events), 1)
        self.assertEqual(review_events[0]["actor_id"], "human:test-manager")
        self.assertEqual(review_events[0]["reason"], "Output and evidence verified")
        self.assertEqual(delegation.list_human_review_queue(reviewer_id="human:test-manager"), [])


    def test_open_human_reviews_transfer_when_agent_manager_changes(self):
        self._activate("industrial_asset")
        task = delegation.create_task("asset_review", "Transfer review", "Check manager transfer", "human:test-manager")
        delegation.assign_task(task["task_id"], "industrial_asset", "human:test-manager", "Assigned")
        delegation.update_task_status(task["task_id"], "in_progress", "industrial_asset", "Started")
        delegation.update_task_status(task["task_id"], "completed", "industrial_asset",
                                      "Finished", "Result awaits manager review")
        changed = registry.assign_human_manager(
            "industrial_asset", "human:new-manager", "human:owner",
            "Manager transition", backup_manager_id="human:new-backup"
        )
        self.assertEqual(changed["transferred_open_reviews"], 1)
        current = delegation.get_task(task["task_id"])
        self.assertEqual(current["human_review"]["manager_id"], "human:new-manager")
        self.assertEqual(current["human_review"]["backup_manager_id"], "human:new-backup")
        self.assertIn("human_review_manager_reassigned",
                      [event["event_type"] for event in current["events"]])

    def test_operations_admin_can_escalate_but_not_confirm_unassigned_task(self):
        self._activate("industrial_asset")
        task = delegation.create_task("asset_review", "Admin escalation", "Review output", "human:test-manager")
        delegation.assign_task(task["task_id"], "industrial_asset", "human:test-manager", "Assigned")
        delegation.update_task_status(task["task_id"], "in_progress", "industrial_asset", "Started")
        delegation.update_task_status(task["task_id"], "completed", "industrial_asset",
                                      "Finished", "Awaiting assigned manager")
        with self.assertRaises(PermissionError):
            delegation.review_task(task["task_id"], "human:ops-admin", "confirm",
                                   "Not the assigned manager", authorized_admin_ids=["human:ops-admin"])
        escalated = delegation.review_task(
            task["task_id"], "human:ops-admin", "escalate", "Escalate to owner",
            authorized_admin_ids=["human:ops-admin"]
        )
        self.assertEqual(escalated["human_review"]["review_status"], "escalated")

    def test_failed_agent_task_is_visible_to_its_manager(self):
        self._activate("industrial_asset")
        task = delegation.create_task("asset_review", "Failed review", "Inspect failure", "human:test-manager")
        delegation.assign_task(task["task_id"], "industrial_asset", "human:test-manager", "Assigned")
        delegation.update_task_status(task["task_id"], "in_progress", "industrial_asset", "Started")
        failed = delegation.update_task_status(task["task_id"], "failed", "industrial_asset", "Source validation failed")
        self.assertEqual(failed["human_review"]["review_status"], "pending")
        self.assertEqual(len(delegation.list_human_review_queue(reviewer_id="human:test-manager")), 1)

    def test_manager_can_return_work_to_review_queue(self):
        self._activate("industrial_asset")
        task = delegation.create_task("asset_review", "Return work", "Check output", "human:test-manager")
        delegation.assign_task(task["task_id"], "industrial_asset", "human:test-manager", "Assigned")
        delegation.update_task_status(task["task_id"], "in_progress", "industrial_asset", "Started")
        delegation.update_task_status(task["task_id"], "completed", "industrial_asset",
                                      "Finished", "Draft result")
        returned = delegation.review_task(task["task_id"], "human:test-manager",
                                           "return", "Evidence is incomplete; revise")
        self.assertEqual(returned["status"], "needs_human_review")
        self.assertEqual(returned["human_review"]["review_status"], "returned")

    def test_task_audit_events_are_append_only(self):
        task = delegation.create_task("workflow_triage", "Triage", "Check queue", "human:test-manager")
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE task_assignment_audit SET reason='tampered' WHERE task_id=?",
                           (task["task_id"],))
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM task_assignment_audit WHERE task_id=?",
                           (task["task_id"],))

    def test_completion_requires_summary_and_preserves_actor_and_time(self):
        self._activate("seo_intelligence")
        task = delegation.create_task("seo_review", "SEO review", "Review metadata", "human:test-manager")
        delegation.assign_task(task["task_id"], "seo_intelligence", "human:test-manager", "Assigned")
        delegation.update_task_status(task["task_id"], "in_progress", "seo_intelligence", "Started")
        with self.assertRaises(ValueError):
            delegation.update_task_status(task["task_id"], "completed", "seo_intelligence", "Done")
        result = delegation.update_task_status(task["task_id"], "completed", "seo_intelligence",
                                               "Completed review", "Found technical and content issues.")
        self.assertEqual(result["status"], "completed")
        self.assertTrue(result["events"][-1]["occurred_at"])
        self.assertEqual(result["events"][-1]["actor_id"], "seo_intelligence")


if __name__ == "__main__":
    unittest.main()
