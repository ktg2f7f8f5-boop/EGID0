from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDBootstrapPermissions(FrappeTestCase):
    def test_authenticated_context_exposes_real_roles_capabilities_and_doctype_permissions(self):
        from egid_core.api.v1 import bootstrap

        finance_roles = ["EGID Finance Officer", "All", "Desk User"]
        with (
            patch.dict(frappe.session, {"user": "finance@example.test"}),
            patch("egid_core.api.v1.bootstrap.frappe.get_roles", return_value=finance_roles),
            patch("egid_core.api.v1.bootstrap.frappe.db.exists", return_value=True),
            patch("egid_core.api.v1.bootstrap.frappe.has_permission", side_effect=lambda doctype, ptype, user: ptype == "read"),
        ):
            context = bootstrap.get_context()

        self.assertTrue(context["authenticated"])
        self.assertEqual(context["user"], "finance@example.test")
        self.assertEqual(context["egid_roles"], ["EGID Finance Officer"])
        self.assertTrue(context["capabilities"]["view_projects"])
        self.assertTrue(context["capabilities"]["review_consultation_payments"])
        self.assertFalse(context["capabilities"]["audit_read_only"])
        self.assertFalse(context["capabilities"]["manage_projects"])
        self.assertTrue(context["permission_matrix"]["EGID Project"]["read"])
        self.assertFalse(context["permission_matrix"]["EGID Project"]["write"])
        self.assertEqual(context["role_descriptions"]["EGID Finance Officer"], "Finance records, finance reviews and assigned tasks")

        # Auditor access is tested with a separate identity, never combined
        # with Finance Officer on the same account.
        with (
            patch.dict(frappe.session, {"user": "auditor@example.test"}),
            patch("egid_core.api.v1.bootstrap.frappe.get_roles", return_value=["EGID Read Only Auditor", "All", "Desk User"]),
            patch("egid_core.api.v1.bootstrap.frappe.db.exists", return_value=True),
            patch("egid_core.api.v1.bootstrap.frappe.has_permission", side_effect=lambda doctype, ptype, user: ptype == "read"),
        ):
            auditor_context = bootstrap.get_context()

        self.assertEqual(auditor_context["egid_roles"], ["EGID Read Only Auditor"])
        self.assertTrue(auditor_context["capabilities"]["view_projects"])
        self.assertTrue(auditor_context["capabilities"]["audit_read_only"])
        self.assertFalse(auditor_context["capabilities"]["review_consultation_payments"])

    def test_guest_context_never_claims_authenticated_account_permissions(self):
        from egid_core.api.v1 import bootstrap

        with (
            patch.dict(frappe.session, {"user": "Guest"}),
            patch("egid_core.api.v1.bootstrap.frappe.get_roles", return_value=["Guest"]),
        ):
            context = bootstrap.get_context()

        self.assertFalse(context["authenticated"])
        self.assertEqual(context["egid_roles"], [])
        self.assertEqual(context["permission_matrix"], {})
        self.assertFalse(context["capabilities"]["manage_projects"])
        self.assertTrue(context["capabilities"]["read_published_assets"])
