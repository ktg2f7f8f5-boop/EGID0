"""The management dashboard: who opens it, what it counts, and what it never shows."""
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1.management import DECISIONS, get_management_overview, get_management_report


class TestManagement(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        # The whole suite makes more accounts than Frappe allows in one hour; the live limit stays as it is.
        limit = patch.dict(frappe.local.conf, {"throttle_user_limit": 10000})
        limit.start()
        self.addCleanup(limit.stop)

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
        self.assertIsNone(rows["Open brokerage cases"]["doctype"])
        self.assertIsInstance(rows["Open brokerage cases"]["count"], int)
        self.assertEqual(rows["Running projects"]["doctype"], "EGID Project")

    def test_every_filter_uses_a_real_field_and_status(self):
        for doctype, filters in ((row[1], row[2]) for rows in DECISIONS.values() for row in rows):
            for field, value in filters.items():
                self.assertIn(value, frappe.get_meta(doctype).get_field(field).options.split("\n"), (doctype, field))

    def test_the_report_counts_the_period_and_the_one_before_it(self):
        self._as("EGID Owner")
        today = frappe.utils.nowdate()
        report = get_management_report(today, today)
        self.assertEqual(report["previous_to"], frappe.utils.add_days(today, -1))
        self.assertTrue(all({"label", "count", "previous"} == set(row) for row in report["activity"]))
        before = report["activity"][0]["count"]
        frappe.set_user("Administrator")
        doc = frappe.new_doc("EGID Service Request")
        doc.update({"request_type": "Service Request", "subject": "Demo", "contact_name": "Private Person", "status": "Received"})
        doc.name = "SR-" + frappe.generate_hash(length=8)
        doc.db_insert()
        self._as("EGID Owner")
        report = get_management_report(today, today)
        self.assertEqual(report["activity"][0]["count"], before + 1)
        self.assertNotIn("Private Person", frappe.as_json(report))

    def test_the_report_shows_money_to_the_owner_and_the_auditor_only(self):
        today = frappe.utils.nowdate()
        for role, sees in (("EGID Owner", True), ("EGID Read Only Auditor", True), ("EGID Project Manager", False)):
            self._as(role)
            self.assertEqual(get_management_report(today, today)["money"] is not None, sees, role)
        for role in ("EGID Finance Officer", "EGID Brokerage Officer"):
            self._as(role)
            self.assertRaises(frappe.PermissionError, get_management_report, today, today)
        self._as("EGID Owner")
        self.assertRaises(frappe.ValidationError, get_management_report, today, frappe.utils.add_days(today, -1))
        self.assertRaises(frappe.ValidationError, get_management_report, "2020-01-01", today)
