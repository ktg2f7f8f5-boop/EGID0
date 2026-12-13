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
        controller = (route_root / "egid_portal.py").read_text()
        self.assertIn("get_my_egid_portal_overview", page)
        self.assertIn("EGID Client", controller)
        self.assertIn("frappe.PermissionError", controller)
        self.assertIn('type:"GET"', page)
        self.assertIn('scope !== "owner_only"', page)
        self.assertIn('amount_due', page)
        self.assertIn('amount_paid', page)
        self.assertIn('remaining_balance', page)
        self.assertIn('payment_status', page)
        self.assertIn('consultation_fee_amount', page)
        self.assertIn('consultation_amount_paid', page)
        self.assertIn('consultation_remaining_balance', page)
        self.assertIn('consultation_due_date', page)
        self.assertIn('Intl.NumberFormat', page)
        self.assertIn('id="egid-portal-map"', page)
        self.assertIn('egid_core.api.v1.assets.list_published', page)
        self.assertIn('coordinate_status === "Verified"', page)
        self.assertIn('verification_status === "Verified"', page)
        self.assertIn('publication_status === "Published"', page)
        self.assertIn('tileerror', page)
        self.assertIn('font-family:inherit;font-size:12px;line-height:1.5', page)
        self.assertNotIn('font:12px/1.5 inherit', page)
        self.assertNotIn('service_role', page)

    def test_customer_portal_route_context_rejects_guest_and_non_client(self):
        from egid_core.www import egid_portal

        with patch.dict(frappe.session, {"user": "Guest"}):
            with self.assertRaises(frappe.PermissionError):
                egid_portal.get_context(frappe._dict())

        with (
            patch.dict(frappe.session, {"user": "finance@example.test"}),
            patch("egid_core.www.egid_portal.frappe.get_roles", return_value=["EGID Finance Officer"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                egid_portal.get_context(frappe._dict())

    def test_customer_portal_route_context_accepts_egid_client(self):
        from egid_core.www import egid_portal

        with (
            patch.dict(frappe.session, {"user": "client@example.test"}),
            patch("egid_core.www.egid_portal.frappe.get_roles", return_value=["EGID Client"]),
            patch("egid_core.www.egid_portal.frappe.db.get_value", side_effect=["Client Name", "client@example.test"]),
        ):
            context = frappe._dict()
            egid_portal.get_context(context)

        self.assertEqual(context.customer_name, "Client Name")
        self.assertEqual(context.customer_email, "client@example.test")
        self.assertEqual(context.show_sidebar, False)


    def test_customer_portal_is_registered_in_native_portal_menu(self):
        items = frappe.get_hooks("standard_portal_menu_items")
        egid_items = [item for item in items if item.get("route") == "/egid-portal"]
        self.assertEqual(len(egid_items), 1)
        self.assertEqual(egid_items[0].get("role"), "EGID Client")
        self.assertEqual(egid_items[0].get("reference_doctype"), "EGID Service Request")

    def test_after_migrate_synchronizes_native_portal_menu(self):
        from egid_core.install import after_migrate

        settings = frappe._dict(sync_menu=lambda: None)
        with (
            patch("egid_core.install.ensure_roles"),
            patch("egid_core.install.frappe.db.exists", return_value=True),
            patch("egid_core.install.frappe.get_single", return_value=settings) as get_single,
        ):
            after_migrate()

        get_single.assert_called_once_with("Portal Settings")
