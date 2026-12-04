"""Focused offline tests for the runtime's security boundaries."""
import unittest

from egid_agents.safety import sanitize_obj, sanitize_text


class SanitizationTests(unittest.TestCase):
    def test_credentials_and_contact_identifiers_are_redacted(self):
        samples = [
            "AIza" + "A" * 30,
            "sk-ant-" + "b" * 30,
            "ghp_" + "c" * 30,
            "Bearer " + "d" * 30,
            "person@example.com",
            "+1 (212) 555-0199",
        ]
        cleaned = sanitize_text(" | ".join(samples))
        for sample in samples:
            self.assertNotIn(sample, cleaned)

    def test_recursive_sanitization_preserves_shape_and_non_text(self):
        result = sanitize_obj({"items": ["contact a@example.com", {"count": 3}], "enabled": True})
        self.assertEqual(result["items"][1]["count"], 3)
        self.assertTrue(result["enabled"])
        self.assertNotIn("a@example.com", result["items"][0])


if __name__ == "__main__":
    unittest.main()
