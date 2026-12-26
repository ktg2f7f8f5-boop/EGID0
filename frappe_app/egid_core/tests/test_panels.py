"""Customers, administration and senior management each get their own layer."""
import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1 import bootstrap, panels


class TestPanels(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")

    def _as(self, *roles, user_type="System User"):
        frappe.set_user("Administrator")
        user = frappe.get_doc({
            "doctype": "User", "email": f"panel-{frappe.generate_hash(length=8)}@example.test",
            "first_name": "Panel Test", "user_type": user_type, "send_welcome_email": 0,
            "roles": [{"role": role} for role in roles],
        }).insert(ignore_permissions=True)
        frappe.set_user(user.name)

    def test_every_staff_role_sees_its_own_complete_panel(self):
        for role, queues in panels.QUEUES.items():
            with self.subTest(role):
                self._as(role)
                panel = panels.get_panel()
                self.assertEqual(panel["layer"], "management" if role == "EGID Owner" else "administration")
                self.assertEqual([row["title_en"] for row in panel["queues"]], [row[1] for row in queues])
                self.assertTrue(bootstrap.get_context()["capabilities"]["view_panel"])

    def test_counts_follow_the_records(self):
        self._as("EGID Project Manager")
        count = lambda: next(row["count"] for row in panels.get_panel()["queues"] if row["title_en"] == "Active projects")
        self.assertEqual(count(), len(frappe.get_all("EGID Project", {"project_status": "Active"})))

    def test_customers_visitors_and_mixed_accounts_have_no_panel(self):
        for roles in (("EGID Client",), ("EGID Expert",), ("EGID Owner", "EGID Finance Officer"), None):
            with self.subTest(roles):
                if roles is None:
                    frappe.set_user("Guest")
                else:
                    self._as(*roles, user_type="Website User" if roles == ("EGID Client",) else "System User")
                self.assertRaises(frappe.PermissionError, panels.get_panel)
                self.assertFalse(bootstrap.get_context()["capabilities"]["view_panel"])
