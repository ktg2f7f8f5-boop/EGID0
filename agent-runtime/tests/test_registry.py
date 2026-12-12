"""Unit tests for the internal agent registry state machine."""
import os
import tempfile
import unittest

from egid_agents import registry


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

    def test_retired_agent_cannot_be_reactivated(self):
        registry.transition_agent("seo", "retired", "test-admin", "Retire unused agent")
        with self.assertRaises(ValueError):
            registry.transition_agent("seo", "testing", "test-admin", "Reactivate")
        item = next(x for x in registry.list_agents() if x["agent_id"] == "seo")
        self.assertEqual(item["status"], "retired")


if __name__ == "__main__":
    unittest.main()
