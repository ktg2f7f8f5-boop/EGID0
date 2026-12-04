"""Regression tests for bounded, read-only GitHub source discovery."""
import unittest

from egid_agents.github_reader import (
    MAX_TOTAL_CHARS,
    _contains_secret,
    _file_priority,
    _safe_path,
)


class GitHubReaderTests(unittest.TestCase):
    def test_context_limit_matches_flow_and_api_contract(self):
        self.assertEqual(MAX_TOTAL_CHARS, 30000)

    def test_unquoted_secret_assignment_is_detected(self):
        self.assertTrue(_contains_secret("API_KEY=sk_live_12345678901234567890"))

    def test_quoted_secret_assignment_is_detected(self):
        self.assertTrue(_contains_secret('password: "super-secret-value-12345"'))

    def test_private_key_marker_is_detected(self):
        self.assertTrue(_contains_secret("-----BEGIN PRIVATE KEY-----"))

    def test_placeholder_without_value_is_not_detected(self):
        self.assertFalse(_contains_secret("API_KEY="))

    def test_github_workflow_is_allowed_but_other_github_files_are_not(self):
        self.assertTrue(_safe_path(".github/workflows/ci.yml"))
        self.assertFalse(_safe_path(".github/CODEOWNERS"))

    def test_environment_and_dependency_paths_are_rejected(self):
        self.assertFalse(_safe_path(".env.example"))
        self.assertFalse(_safe_path("node_modules/package/index.js"))

    def test_core_runtime_files_are_prioritized(self):
        self.assertLess(
            _file_priority("agent-runtime/src/egid_agents/api.py"),
            _file_priority("docs/overview.md"),
        )


if __name__ == "__main__":
    unittest.main()
