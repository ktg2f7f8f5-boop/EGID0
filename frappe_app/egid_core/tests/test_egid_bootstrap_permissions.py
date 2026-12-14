from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDBootstrapPermissions(FrappeTestCase):
    def test_authenticated_context_exposes_real_roles_capabilities_and_doctype_permissions(self):
        from egid_core.api.v1 import bootstrap

        roles = [
            "EGID Finance Officer",
            "EGID Read Only Auditor",
            "All",
            "Desk User",
        ]
        with (
            patch.dict(frappe.session, {"user": "finance@example.test"}),
            patch("egid_core.api.v1.bootstrap.frappe.get_roles", return_value=roles),
            patch("egid_core.api.v1.bootstrap.frappe.db.exists", return_value=True),
            patch("egid_core.api.v1.bootstrap.frappe.has_permission", side_effect=lambda doctype, ptype, user: ptype == "read"),
        ):
            context = bootstrap.get_context()

        self.assertTrue(context["authenticated"])
        self.assertEqual(context["user"], "finance@example.test")
        self.assertEqual(context["egid_roles"], ["EGID Finance Officer", "EGID Read Only Auditor"])
        self.assertTrue(context["capabilities"]["view_projects"])
        self.assertTrue(context["capabilities"]["review_consultation_payments"])
        self.assertTrue(context["capabilities"]["audit_read_only"])
        self.assertFalse(context["capabilities"]["manage_projects"])
        self.assertTrue(context["permission_matrix"]["EGID Project"]["read"])
        self.assertFalse(context["permission_matrix"]["EGID Project"]["write"])
        self.assertEqual(context["role_descriptions"]["EGID Finance Officer"], "الاطلاع المالي والمراجعات المالية والمهام المسندة")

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
