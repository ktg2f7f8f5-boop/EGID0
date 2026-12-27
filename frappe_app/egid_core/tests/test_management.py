"""The management dashboard: who opens it, what it counts, and what it never shows."""
import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1.management import DECISIONS, get_management_overview


class TestManagement(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")

    def _as(self, *roles, user_type="System User"):
        frappe.set_user("Administrator")
        user = frappe.get_doc({
            "doctype": "User", "email": f"top-{frappe.generate_hash(length=10)}@example.test", "first_name": "Top",
            "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role} for role in roles]}).insert(ignore_permissions=True).name
        frappe.set_user(user)
        return user

    def test_only_management_opens_it(self):
        for roles, kind in ((("EGID Client",), "Website User"), (("EGID Finance Officer",), "System User"),
                            (("EGID Brokerage Officer",), "System User"), (("EGID Owner", "EGID Finance Officer"), "System User")):
            self._as(*roles, user_type=kind)
            self.assertRaises(frappe.PermissionError, get_management_overview)
        frappe.set_user("Guest")
        self.assertRaises(frappe.PermissionError, get_management_overview)

    def test_the_owner_sees_what_waits_for_them(self):
        def waiting():
            return {row["label"]: row["count"] for row in get_management_overview()["decisions"]}["Site content"]
        self._as("EGID Owner")
        before = waiting()
        self._as("EGID Project Manager")
        frappe.get_doc({"doctype": "EGID Site Item", "kind": "News", "title_ar": "خبر", "title_en": "News"}).insert()
        self._as("EGID Owner")
        self.assertEqual(waiting(), before + 1)

    def test_a_list_opens_only_for_a_role_that_may_read_it(self):
        self._as("EGID Owner")
        rows = {row["label"]: row for group in get_management_overview()["groups"] for row in group["items"]}
        self.assertIsNone(rows["Published opportunities"]["doctype"])
        self.assertIsInstance(rows["Published opportunities"]["count"], int)
        self.assertEqual(rows["Running projects"]["doctype"], "EGID Project")

    def test_every_filter_uses_a_real_field_and_status(self):
        for doctype, filters in ((row[1], row[2]) for rows in DECISIONS.values() for row in rows):
            for field, value in filters.items():
                self.assertIn(value, frappe.get_meta(doctype).get_field(field).options.split("\n"), (doctype, field))
