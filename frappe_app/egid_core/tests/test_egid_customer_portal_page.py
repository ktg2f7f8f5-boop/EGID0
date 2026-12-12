import json
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDCustomerPortalPage(FrappeTestCase):
    def test_customer_portal_route_is_installed_and_authenticated(self):
        app_root = Path(__file__).resolve().parents[1]
        route_root = app_root / "www"
        self.assertTrue((route_root / "egid_portal.py").is_file())
        page = (route_root / "egid-portal.html").read_text()
        controller = (route_root / "egid-portal.py").read_text()
        self.assertIn("get_my_egid_portal_overview", page)
        self.assertIn("EGID Client", controller)
        self.assertIn("frappe.PermissionError", controller)
        self.assertIn('type:"GET"', page)
        self.assertIn('scope !== "owner_only"', page)

    def test_customer_portal_route_context_rejects_guest_and_non_client(self):
        from egid_core.www import egid_portal

        with patch.object(frappe.session, "user", "Guest"):
            with self.assertRaises(frappe.PermissionError):
                egid_portal.get_context(frappe._dict())

        with (
            patch.object(frappe.session, "user", "finance@example.test"),
            patch("egid_core.www.egid_portal.frappe.get_roles", return_value=["EGID Finance Officer"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                egid_portal.get_context(frappe._dict())

    def test_customer_portal_route_context_accepts_egid_client(self):
        from egid_core.www import egid_portal

        with (
            patch.object(frappe.session, "user", "client@example.test"),
            patch("egid_core.www.egid_portal.frappe.get_roles", return_value=["EGID Client"]),
            patch("egid_core.www.egid_portal.frappe.db.get_value", side_effect=["Client Name", "client@example.test"]),
        ):
            context = frappe._dict()
            egid_portal.get_context(context)

        self.assertEqual(context.customer_name, "Client Name")
        self.assertEqual(context.customer_email, "client@example.test")
        self.assertEqual(context.show_sidebar, False)
