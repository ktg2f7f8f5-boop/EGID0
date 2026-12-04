import sys
import unittest
from pathlib import Path

# The repository folder uses a hyphen; add it as an import root for this test run.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from policy.guardrails import (
    Action,
    Approval,
    PolicyViolation,
    TaskScope,
    authorize_action,
    preserve_disagreement,
    require_verified_evidence,
    validate_scope,
)


VALID_SCOPE = TaskScope(
    repository="ktg2f7f8f5-boop/EGID0",
    branch="audit/initial-baseline",
    commit_sha="a" * 40,
)


class GuardrailTests(unittest.TestCase):
    def test_allows_pinned_egid0_read(self):
        validate_scope(VALID_SCOPE)
        authorize_action(Action.READ_REPOSITORY, scope=VALID_SCOPE)

    def test_rejects_other_repository(self):
        scope = TaskScope("other/project", "audit/initial-baseline", "a" * 40)
        with self.assertRaises(PolicyViolation):
            validate_scope(scope)

    def test_rejects_main_branch(self):
        scope = TaskScope("ktg2f7f8f5-boop/EGID0", "main", "a" * 40)
        with self.assertRaises(PolicyViolation):
            validate_scope(scope)

    def test_requires_full_commit_sha(self):
        scope = TaskScope("ktg2f7f8f5-boop/EGID0", "audit/initial-baseline", "abc123")
        with self.assertRaises(PolicyViolation):
            validate_scope(scope)

    def test_rejects_real_data_and_production_access(self):
        real_data = TaskScope(
            "ktg2f7f8f5-boop/EGID0", "audit/initial-baseline", "a" * 40,
            synthetic_data_only=False,
        )
        with self.assertRaises(PolicyViolation):
            validate_scope(real_data)

        production = TaskScope(
            "ktg2f7f8f5-boop/EGID0", "audit/initial-baseline", "a" * 40,
            production_access=True,
        )
        with self.assertRaises(PolicyViolation):
            validate_scope(production)

    def test_owner_approval_does_not_bypass_foundation_policy(self):
        approval = Approval(
            owner_approved=True,
            task_id="T-1",
            commit_sha="a" * 40,
            diff_hash="b" * 64,
            action=Action.MERGE.value,
        )
        with self.assertRaises(PolicyViolation):
            authorize_action(Action.MERGE, scope=VALID_SCOPE, approval=approval)

    def test_verified_finding_requires_evidence(self):
        with self.assertRaises(PolicyViolation):
            require_verified_evidence(
                claim_type="verified_fact", status="verified", evidence=[]
            )

    def test_verified_finding_requires_fact_classification(self):
        with self.assertRaises(PolicyViolation):
            require_verified_evidence(
                claim_type="hypothesis",
                status="verified",
                evidence=[{"reference": "file.py:10", "description": "Observed"}],
            )

    def test_preserves_all_disagreements(self):
        findings = [{"agent": "claude", "claim": "A"}, {"agent": "deepseek", "claim": "B"}]
        self.assertEqual(preserve_disagreement(findings), findings)


if __name__ == "__main__":
    unittest.main()
