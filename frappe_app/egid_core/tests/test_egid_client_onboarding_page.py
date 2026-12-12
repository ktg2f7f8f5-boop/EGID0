from pathlib import Path

from frappe.tests.utils import FrappeTestCase


class TestEGIDClientOnboardingPage(FrappeTestCase):
    def test_public_registration_page_exposes_controlled_application_form(self):
        app_root = Path(__file__).resolve().parents[1]
        page = app_root / "www" / "egid-register.html"
        controller = app_root / "www" / "egid-register.py"
        self.assertTrue(page.is_file())
        self.assertTrue(controller.is_file())
        html = page.read_text()
        self.assertIn("submit_client_onboarding", html)
        self.assertIn("privacy_consent", html)
        self.assertIn("لا ينشئ حساباً تلقائياً", html)
        self.assertIn("role=\"status\"", html)
