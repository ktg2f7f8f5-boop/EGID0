"""Additional integration coverage for backup-manager review and immutable task audit."""
import os
import sqlite3
import tempfile
import unittest

from egid_agents import delegation, registry


class BackupManagerReviewIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp.name, "audit.sqlite3")
        os.environ["EGID_AGENT_AUDIT_DB"] = self.db_path
        registry.initialize_registry()
        delegation.initialize_delegation()
        registry.transition_agent("industrial_asset", "testing", "human:test-owner", "Prepare isolated review test")
        registry.transition_agent("industrial_asset", "approved", "human:test-owner", "Contract checks passed", "TEST-REVIEW-1")
        registry.assign_human_manager(
            "industrial_asset", "human:direct-manager", "human:test-owner",
            "Assign direct and backup review owners", backup_manager_id="human:backup-manager"
        )
        registry.transition_agent("industrial_asset", "active", "human:test-owner", "Activate isolated test agent", "APPROVAL-REVIEW-1")

    def tearDown(self):
        os.environ.pop("EGID_AGENT_AUDIT_DB", None)
        self.temp.cleanup()

    def _completed_task(self):
        task = delegation.create_task(
            "asset_review", "Backup manager review", "Review bounded advisory output",
            "human:direct-manager", preferred_agent_id="industrial_asset"
        )
        delegation.assign_task(task["task_id"], "industrial_asset", "human:direct-manager", "Assign to active specialist")
        delegation.update_task_status(task["task_id"], "in_progress", "industrial_asset", "Work started")
        return delegation.update_task_status(
            task["task_id"], "completed", "industrial_asset", "Work completed",
            "Evidence-backed advisory result"
        )

    def test_backup_manager_can_confirm_and_is_recorded_as_actual_reviewer(self):
        completed = self._completed_task()
        self.assertEqual(completed["human_review"]["manager_id"], "human:direct-manager")
        self.assertEqual(completed["human_review"]["backup_manager_id"], "human:backup-manager")

        reviewed = delegation.review_task(
            completed["task_id"], "human:backup-manager", "confirm",
            "Backup manager verified the result and evidence"
        )

        self.assertEqual(reviewed["human_review"]["review_status"], "confirmed")
        self.assertEqual(reviewed["human_review"]["reviewer_id"], "human:backup-manager")
        event = [x for x in reviewed["events"] if x["event_type"] == "human_review_confirmed"][-1]
        self.assertEqual(event["actor_id"], "human:backup-manager")
        self.assertEqual(event["reason"], "Backup manager verified the result and evidence")

    def test_task_audit_is_append_only(self):
        completed = self._completed_task()
        event = completed["events"][0]
        with sqlite3.connect(self.db_path) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute(
                    "UPDATE task_assignment_audit SET reason=? WHERE event_id=?",
                    ("tampered", event["event_id"]),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute(
                    "DELETE FROM task_assignment_audit WHERE event_id=?",
                    (event["event_id"],),
                )


if __name__ == "__main__":
    unittest.main()
