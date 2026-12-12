"""Focused tests for safe, bounded GitHub repository context selection."""
import unittest

from egid_agents import github_reader


class GitHubReaderPolicyTests(unittest.TestCase):
    def test_context_limit_matches_flow_limit(self):
        self.assertEqual(github_reader.MAX_TOTAL_CHARS, 30000)

    def test_allows_only_workflow_files_under_github(self):
        self.assertTrue(github_reader._safe_path(".github/workflows/ci.yml"))
        self.assertFalse(github_reader._safe_path(".github/BUGBOT.md"))
        self.assertFalse(github_reader._safe_path(".github/workflows/secrets.json"))

    def test_prioritizes_runtime_and_security_files(self):
        ordered = sorted(
            ["README.md", "agent-runtime/src/egid_agents/api.py",
             "agent-runtime/tests/test_api_security.py"],
            key=github_reader._file_priority,
        )
        self.assertEqual(ordered[0], "agent-runtime/src/egid_agents/api.py")
        self.assertEqual(ordered[1], "agent-runtime/tests/test_api_security.py")

    def test_does_not_block_generic_documentation_words(self):
        self.assertFalse(github_reader._contains_secret(
            "Documentation: the API token is configured by the administrator."
        ))

    def test_blocks_known_token_shapes_and_private_keys(self):
        self.assertTrue(github_reader._contains_secret("ghp_" + "A" * 30))
        self.assertTrue(github_reader._contains_secret(
            "-----BEGIN PRIVATE KEY-----\\nexample\\n-----END PRIVATE KEY-----"
        ))


if __name__ == "__main__":
    unittest.main()
