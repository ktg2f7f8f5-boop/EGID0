import hashlib
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase


APP_ROOT = Path(__file__).resolve().parents[1]


def _cache_mock():
    cache = MagicMock()
    cache.make_key.side_effect = lambda value: value
    cache.eval.return_value = 1
    return cache


class TestEGIDClientOnboarding(FrappeTestCase):
    def test_public_submission_does_not_create_user_or_grant_role(self):
        from egid_core.api.v1 import onboarding

        inserted = frappe._dict(name="EGID-ONB-00001", status="Pending Review")
        doc = MagicMock()
        doc.name = inserted.name
        doc.status = inserted.status

        with (
            patch.object(onboarding.frappe.db, "exists", return_value=False),
            patch("egid_core.api.v1.onboarding.frappe.cache", return_value=_cache_mock()),
            patch.object(onboarding, "_", side_effect=lambda text: text),
            patch.object(onboarding.frappe, "get_doc", return_value=doc) as get_doc,
            patch.object(onboarding.frappe, "get_roles") as get_roles,
        ):
            result = onboarding.submit_client_onboarding(
                applicant_name="Test Client",
                email="client@example.test",
                preferred_channel="Email",
                privacy_consent=1,
            )

        self.assertEqual(result["status"], "Pending Review")
        self.assertTrue(result["status_token"])
        self.assertIn("لم يتم إنشاء حساب", result["message"])
        get_roles.assert_not_called()
        payload = get_doc.call_args.args[0]
        self.assertEqual(payload["doctype"], "EGID Client Onboarding")
        self.assertEqual(payload["status"], "Pending Review")
        self.assertNotIn("password", payload)
        self.assertNotIn("roles", payload)
        self.assertEqual(
            payload["status_token_hash"],
            hashlib.sha256(result["status_token"].encode("utf-8")).hexdigest(),
        )

    def test_submission_requires_explicit_privacy_consent(self):
        from egid_core.api.v1 import onboarding

        with self.assertRaises(Exception):
            onboarding.submit_client_onboarding(
                applicant_name="Test Client",
                email="client@example.test",
                preferred_channel="Email",
                privacy_consent=0,
            )

    def test_submission_requires_contact_matching_preferred_channel(self):
        from egid_core.api.v1 import onboarding

        with self.assertRaises(Exception):
            onboarding.submit_client_onboarding(
                applicant_name="Test Client",
                email="client@example.test",
                preferred_channel="WhatsApp",
                privacy_consent=1,
            )

    def test_duplicate_check_checks_email_and_phone_independently(self):
        from egid_core.api.v1 import onboarding

        with (
            patch("egid_core.api.v1.onboarding.frappe.cache", return_value=_cache_mock()),
            patch.object(onboarding.frappe.db, "exists", side_effect=[False, True]) as exists,
            patch.object(onboarding.frappe, "get_doc") as get_doc,
        ):
            with self.assertRaises(Exception):
                onboarding.submit_client_onboarding(
                    applicant_name="Test Client",
                    email="client@example.test",
                    phone="+201001234567",
                    preferred_channel="Email",
                    privacy_consent=1,
                )

        self.assertEqual(exists.call_count, 2)
        get_doc.assert_not_called()

    def test_review_requires_authorized_verification_role(self):
        from egid_core.api.v1 import onboarding

        with (
            patch.dict(frappe.session, {"user": "staff@example.test"}),
            patch("egid_core.api.v1.onboarding.frappe.get_roles", return_value=["EGID Finance Officer"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                onboarding.review_client_onboarding("EGID-ONB-00001", "Approve")

    def test_approval_cannot_skip_under_verification_stage(self):
        from egid_core.api.v1 import onboarding

        application = frappe._dict(name="EGID-ONB-00001", status="Pending Review")
        with (
            patch.dict(frappe.session, {"user": "reviewer@example.test"}),
            patch("egid_core.api.v1.onboarding.frappe.get_roles", return_value=["EGID Verification Officer"]),
            patch("egid_core.api.v1.onboarding.frappe.get_doc", return_value=application),
        ):
            with self.assertRaises(Exception):
                onboarding.review_client_onboarding(
                    "EGID-ONB-00001",
                    "Approve",
                    identity_verified=1,
                    verification_method="In-person review",
                    verification_reference="manual-check-001",
                    target_user="client@example.test",
                )

    def test_approval_requires_contact_match(self):
        from egid_core.api.v1 import onboarding

        application = frappe._dict(
            name="EGID-ONB-00001",
            status="Under Verification",
            email="applicant@example.test",
            phone="",
            review_note="",
        )
        user = frappe._dict(
            name="applicant@example.test",
            email="different@example.test",
            enabled=1,
            user_type="Website User",
            mobile_no="",
            phone="",
        )
        with (
            patch.dict(frappe.session, {"user": "verifier@example.test"}),
            patch(
                "egid_core.api.v1.onboarding.frappe.get_roles",
                side_effect=lambda user=None: ["EGID Verification Officer"] if user == "verifier@example.test" else [],
            ),
            patch("egid_core.api.v1.onboarding.frappe.get_doc", side_effect=[application, user]),
            patch("egid_core.api.v1.onboarding.frappe.db.exists", return_value=True),
        ):
            with self.assertRaises(Exception):
                onboarding.review_client_onboarding(
                    "EGID-ONB-00001",
                    "Approve",
                    identity_verified=1,
                    verification_method="Official company email",
                    verification_reference="manual-check-001",
                    target_user="applicant@example.test",
                )

    def test_approval_rejects_internal_system_users(self):
        from egid_core.api.v1 import onboarding

        application = frappe._dict(
            name="EGID-ONB-00002",
            status="Under Verification",
            email="staff@example.test",
            phone="",
            review_note="",
        )
        user = frappe._dict(
            name="staff@example.test",
            email="staff@example.test",
            enabled=1,
            user_type="System User",
            add_roles=MagicMock(),
        )
        with (
            patch.dict(frappe.session, {"user": "verifier@example.test"}),
            patch(
                "egid_core.api.v1.onboarding.frappe.get_roles",
                side_effect=lambda user=None: ["EGID Verification Officer"] if user == "verifier@example.test" else [],
            ),
            patch("egid_core.api.v1.onboarding.frappe.get_doc", side_effect=[application, user]),
            patch("egid_core.api.v1.onboarding.frappe.db.exists", return_value=True),
        ):
            with self.assertRaises(Exception):
                onboarding.review_client_onboarding(
                    "EGID-ONB-00002",
                    "Approve",
                    identity_verified=1,
                    verification_method="Official company email",
                    verification_reference="manual-check-002",
                    target_user="staff@example.test",
                )
        user.add_roles.assert_not_called()

    def test_approval_grants_only_egid_client_after_verification(self):
        from egid_core.api.v1 import onboarding

        application = frappe._dict(
            name="EGID-ONB-00003",
            status="Under Verification",
            email="client@example.test",
            phone="+201001234567",
            review_note="",
            save=MagicMock(),
            add_comment=MagicMock(),
        )
        user = frappe._dict(
            name="client@example.test",
            email="client@example.test",
            enabled=1,
            user_type="Website User",
            mobile_no="+201001234567",
            phone="",
            flags=frappe._dict(),
            add_roles=MagicMock(),
        )
        with (
            patch.dict(frappe.session, {"user": "verifier@example.test"}),
            patch(
                "egid_core.api.v1.onboarding.frappe.get_roles",
                side_effect=lambda user=None: ["EGID Verification Officer"] if user == "verifier@example.test" else [],
            ),
            patch("egid_core.api.v1.onboarding.frappe.get_doc", side_effect=[application, user]),
            patch("egid_core.api.v1.onboarding.frappe.db.exists", return_value=True),
        ):
            result = onboarding.review_client_onboarding(
                "EGID-ONB-00003",
                "Approve",
                identity_verified=1,
                verification_method="Official company email",
                verification_reference="verified-email-003",
                target_user="client@example.test",
                review_note="Identity checked",
            )

        self.assertEqual(result["status"], "Approved")
        self.assertEqual(result["role_granted"], "EGID Client")
        user.add_roles.assert_called_once_with("EGID Client")
        self.assertEqual(application.status, "Approved")
        self.assertEqual(application.target_user, "client@example.test")
        application.save.assert_called_once_with(ignore_permissions=True)
        application.add_comment.assert_called_once()

    def test_status_lookup_requires_valid_tracking_token(self):
        from egid_core.api.v1 import onboarding

        token = "test-one-time-status-token"
        stored_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        record = frappe._dict(status="Under Verification", status_token_hash=stored_hash)
        with patch("egid_core.api.v1.onboarding.frappe.db.get_value", return_value=record):
            result = onboarding.get_client_onboarding_status("EGID-ONB-00004", token)
            self.assertEqual(result["status"], "Under Verification")
            with self.assertRaises(frappe.PermissionError):
                onboarding.get_client_onboarding_status("EGID-ONB-00004", "wrong-token")

    def test_onboarding_doctype_has_restricted_permissions_and_private_tracking_hash(self):
        schema = json.loads(
            (APP_ROOT / "egid_governance/doctype/egid_client_onboarding/egid_client_onboarding.json").read_text()
        )
        roles = {row["role"] for row in schema["permissions"]}
        self.assertEqual(roles, {"System Manager", "EGID Verification Officer"})
        self.assertNotIn("EGID Client", roles)
        self.assertNotIn("EGID Read Only Auditor", roles)
        fields = {field["fieldname"]: field for field in schema["fields"]}
        self.assertTrue(fields["status_token_hash"]["hidden"])
        self.assertEqual(fields["status_token_hash"]["permlevel"], 1)
        self.assertEqual(fields["preferred_channel"]["options"].splitlines(), ["Phone", "Email", "WhatsApp"])
        self.assertIn("Approved", fields["status"]["options"].splitlines())
