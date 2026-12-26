from pathlib import Path

from frappe.tests.utils import FrappeTestCase


class TestEGIDClientOnboardingPage(FrappeTestCase):
    def test_public_registration_page_exposes_controlled_application_and_status_forms(self):
        app_root = Path(__file__).resolve().parents[1]
        page = app_root / "www" / "egid-register.html"
        controller = app_root / "www" / "egid_register.py"
        self.assertTrue(page.is_file())
        self.assertTrue(controller.is_file())
        self.assertFalse((app_root / "www" / "egid-register.py").exists())
        html = page.read_text()
        self.assertIn("submit_client_onboarding", html)
        self.assertIn("get_client_onboarding_status", html)
        self.assertIn("status_token", html)
        self.assertIn("privacy_consent", html)
        self.assertIn("لا يمنح صلاحية EGID", html)
        self.assertIn("/login#signup", html)
        self.assertIn('role="status"', html)

    def test_native_desk_review_actions_are_registered(self):
        app_root = Path(__file__).resolve().parents[1]
        hooks = (app_root / "hooks.py").read_text()
        script = app_root / "public" / "js" / "egid-client-onboarding.js"
        self.assertTrue(script.is_file())
        self.assertIn('"EGID Client Onboarding": "public/js/egid-client-onboarding.js"', hooks)
        js = script.read_text()
        for action in (
            "review_client_onboarding",
            "suspend_egid_client",
            "reinstate_egid_client",
            "EGID Verification Officer",
        ):
            self.assertIn(action, js)
