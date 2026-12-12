from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDClientOnboarding(FrappeTestCase):
    def test_public_submission_does_not_create_user_or_grant_role(self):
        from egid_core.api.v1 import onboarding

        inserted = frappe._dict(name="EGID-ONB-00001", status="Pending Review")
        with (
            patch.object(onboarding.frappe.db, "exists", return_value=False),
            patch.object(onboarding.frappe, "get_doc", return_value=MagicMock(**{"insert.return_value": None, "name": inserted.name, "status": inserted.status})) as get_doc,
            patch.object(onboarding.frappe, "get_roles") as get_roles,
        ):
            result = onboarding.submit_client_onboarding(
                applicant_name="Test Client", email="client@example.test",
                privacy_consent=1
            )
        self.assertEqual(result["status"], "Pending Review")
        self.assertIn("لم يتم إنشاء حساب", result["message"])
        get_roles.assert_not_called()
        self.assertEqual(get_doc.call_args.args[0]["doctype"], "EGID Client Onboarding")

    def test_submission_requires_explicit_privacy_consent(self):
        from egid_core.api.v1 import onboarding

        with self.assertRaises(Exception):
            onboarding.submit_client_onboarding(
                applicant_name="Test Client", email="client@example.test",
                privacy_consent=0
            )

    def test_review_requires_authorized_verification_role(self):
        from egid_core.api.v1 import onboarding

        with (
            patch.dict(frappe.session, {"user": "staff@example.test"}),
            patch("egid_core.api.v1.onboarding.frappe.get_roles", return_value=["EGID Finance Officer"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                onboarding.review_client_onboarding("EGID-ONB-00001", "Approve")

    def test_approval_requires_identity_verification_and_contact_match(self):
        from egid_core.api.v1 import onboarding

        application = frappe._dict(
            name="EGID-ONB-00001", status="Under Verification",
            email="applicant@example.test", phone="", review_note=""
        )
        user = frappe._dict(
            name="applicant@example.test", email="different@example.test",
            enabled=1, mobile_no="", phone=""
        )
        with (
            patch.dict(frappe.session, {"user": "verifier@example.test"}),
            patch("egid_core.api.v1.onboarding.frappe.get_roles", return_value=["EGID Verification Officer"]),
            patch("egid_core.api.v1.onboarding.frappe.get_doc", side_effect=[application, user]),
            patch("egid_core.api.v1.onboarding.frappe.db.exists", return_value=True),
        ):
            with self.assertRaises(Exception):
                onboarding.review_client_onboarding(
                    "EGID-ONB-00001", "Approve", identity_verified=1,
                    verification_method="Official company email",
                    verification_reference="manual-check-001",
                    target_user="applicant@example.test"
                )

    def test_onboarding_doctype_has_no_client_or_guest_permissions(self):
        import json
        from pathlib import Path

        app_root = Path(__file__).resolve().parents[1]
        schema = json.loads((
            app_root / "egid_governance/doctype/egid_client_onboarding/egid_client_onboarding.json"
        ).read_text())
        roles = {row["role"] for row in schema["permissions"]}
        self.assertNotIn("EGID Client", roles)
        self.assertNotIn("All", roles)
