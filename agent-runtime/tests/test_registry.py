"""Unit tests for the internal agent registry state machine."""
import os
import sqlite3
import tempfile
import unittest

from egid_agents import registry, delegation


class AgentRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        os.environ["EGID_AGENT_AUDIT_DB"] = os.path.join(self.temp.name, "audit.sqlite3")

    def tearDown(self):
        os.environ.pop("EGID_AGENT_AUDIT_DB", None)
        self.temp.cleanup()

    def test_seed_is_idempotent_and_internal_only(self):
        first = registry.list_agents()
        second = registry.list_agents()
        self.assertEqual(len(first), 17)
        self.assertEqual(len(second), 17)
        self.assertTrue(all(x["status"] == "draft" for x in second))
        self.assertTrue(all(x["internal_only"] == 1 for x in second))
        self.assertTrue(all(x["customer_contact"] == 0 for x in second))
        self.assertTrue(all(x["decision_authority"] == 0 for x in second))
        expected_specialists = {
            "research_growth_intelligence", "reverse_engineering_research",
            "market_competitor_intelligence", "seo_intelligence",
            "marketing_growth", "ai_governance_oversight",
        }
        self.assertTrue(expected_specialists.issubset({x["agent_id"] for x in second}))
        self.assertTrue(all(x["status"] == "draft" for x in second
                            if x["agent_id"] in expected_specialists))

    def test_happy_path_requires_evidence_to_activate_and_audits(self):
        registry.transition_agent("industrial_asset", "testing", "test-admin", "Begin tests")
        registry.transition_agent("industrial_asset", "approved", "test-admin", "Tests passed", "QA-42")
        with self.assertRaises(ValueError):
            registry.transition_agent("industrial_asset", "active", "test-admin", "Activate")
        registry.assign_human_manager(
            "industrial_asset", "human:manager-1", "human:owner-1",
            "Assign accountable manager"
        )
        event = registry.transition_agent(
            "industrial_asset", "active", "test-admin", "Approved pilot", "APPROVAL-7"
        )
        self.assertEqual(event["from_status"], "approved")
        self.assertEqual(event["to_status"], "active")
        history = registry.lifecycle_history("industrial_asset")
        self.assertEqual(len(history), 3)
        self.assertEqual(history[-1]["evidence_ref"], "APPROVAL-7")

    def test_invalid_transition_does_not_change_state(self):
        with self.assertRaises(ValueError):
            registry.transition_agent("brokerage", "active", "test-admin", "Skip gates", "REF-1")
        item = next(x for x in registry.list_agents() if x["agent_id"] == "brokerage")
        self.assertEqual(item["status"], "draft")
        self.assertEqual(registry.lifecycle_history("brokerage"), [])

    def test_default_escalation_exists_but_direct_manager_is_required_for_activation(self):
        supervision = registry.get_agent_supervision("industrial_asset")
        self.assertIsNone(supervision["manager_id"])
        self.assertEqual(supervision["escalation_authority"], "egid_owner_and_senior_management")
        registry.transition_agent("industrial_asset", "testing", "test-admin", "Begin tests")
        registry.transition_agent("industrial_asset", "approved", "test-admin", "Tests passed", "QA-1")
        with self.assertRaisesRegex(ValueError, "direct human manager"):
            registry.transition_agent("industrial_asset", "active", "test-admin", "Activate", "APPROVAL-1")

    def test_human_manager_assignment_and_audit(self):
        assignment = registry.assign_human_manager(
            "industrial_asset", "human:manager-17", "human:owner-1",
            "Assign accountable manager", "asset and brokerage quality review",
            "human:backup-4"
        )
        self.assertEqual(assignment["manager_id"], "human:manager-17")
        self.assertEqual(assignment["backup_manager_id"], "human:backup-4")
        self.assertEqual(assignment["escalation_authority"], "egid_owner_and_senior_management")
        history = registry.human_supervision_history("industrial_asset")
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["assigned_by"], "human:owner-1")

    def test_manager_assignment_rejects_non_human_or_self_backup(self):
        with self.assertRaises(ValueError):
            registry.assign_human_manager("brokerage", "agent:brokerage", "human:owner-1", "Invalid manager")
        with self.assertRaises(ValueError):
            registry.assign_human_manager("brokerage", "human:manager-1", "human:owner-1",
                                           "Invalid backup", backup_manager_id="human:manager-1")

    def test_task_creation_idempotency_returns_existing_task_and_rejects_payload_reuse(self):
        first = delegation.create_task(
            "asset_review", "Verify industrial asset", "Check title and utility evidence",
            "human:requester-1", preferred_agent_id="industrial_asset",
            idempotency_key="asset-review-2026-001"
        )
        repeated = delegation.create_task(
            "asset_review", "Verify industrial asset", "Check title and utility evidence",
            "human:requester-1", preferred_agent_id="industrial_asset",
            idempotency_key="asset-review-2026-001"
        )
        self.assertEqual(first["task_id"], repeated["task_id"])
        self.assertEqual(first["status"], "queued")
        self.assertEqual(len(repeated["events"]), 1)
        with self.assertRaises(delegation.IdempotencyConflictError):
            delegation.create_task(
                "asset_review", "Different asset request", "Different payload",
                "human:requester-1", preferred_agent_id="industrial_asset",
                idempotency_key="asset-review-2026-001"
            )
        tasks = delegation.list_tasks(limit=20)
        self.assertEqual(
            len([task for task in tasks if task.get("idempotency_key") == "asset-review-2026-001"]),
            1
        )

    def test_backup_manager_change_transfers_open_review_even_when_direct_manager_is_unchanged(self):
        registry.list_agents()
        delegation.initialize_delegation()
        registry.assign_human_manager(
            "industrial_asset", "human:manager-1", "human:owner-1",
            "Initial manager assignment", backup_manager_id="human:backup-old"
        )
        now = "2026-12-12T00:00:00+00:00"
        with registry._connect() as db:
            db.execute("""INSERT INTO delegated_tasks
                (task_id,task_type,title,description,requested_by,assigned_agent_id,
                 status,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                ("task-backup-change","asset_review","Review asset","Verify record",
                 "human:requester","industrial_asset","assigned",now,now))
            db.execute("""INSERT INTO task_human_reviews
                (task_id,manager_id,backup_manager_id,review_status,updated_at)
                VALUES(?,?,?,?,?)""",
                ("task-backup-change","human:manager-1","human:backup-old",
                 "pending",now))

        result = registry.assign_human_manager(
            "industrial_asset", "human:manager-1", "human:owner-1",
            "Update backup manager", backup_manager_id="human:backup-new"
        )
        with registry._connect() as db:
            review = db.execute(
                "SELECT manager_id,backup_manager_id FROM task_human_reviews WHERE task_id=?",
                ("task-backup-change",)
            ).fetchone()
        self.assertEqual(result["transferred_open_reviews"], 1)
        self.assertEqual(review["manager_id"], "human:manager-1")
        self.assertEqual(review["backup_manager_id"], "human:backup-new")

    def test_retired_agent_cannot_be_reactivated(self):
        registry.transition_agent("seo", "retired", "test-admin", "Retire unused agent")
        with self.assertRaises(ValueError):
            registry.transition_agent("seo", "testing", "test-admin", "Reactivate")
        item = next(x for x in registry.list_agents() if x["agent_id"] == "seo")
        self.assertEqual(item["status"], "retired")


    def test_lifecycle_audit_is_append_only(self):
        registry.transition_agent("brokerage", "testing", "human:manager-1", "Begin controlled test")
        history = registry.lifecycle_history("brokerage")
        self.assertEqual(len(history), 1)
        with sqlite3.connect(os.environ["EGID_AGENT_AUDIT_DB"]) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE agent_lifecycle_audit SET reason='tampered' WHERE agent_id='brokerage'")
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM agent_lifecycle_audit WHERE agent_id='brokerage'")
        self.assertEqual(len(registry.lifecycle_history("brokerage")), 1)


if __name__ == "__main__":
    unittest.main()
