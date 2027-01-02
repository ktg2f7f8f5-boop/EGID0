"""Closing a section stops new work in it, tells visitors when it should return, and never blocks a complaint."""
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_to_date, now_datetime

from egid_core import control_center, site_content
from egid_core.api.v1 import requests
from egid_core.api.v1.site_content import get_content


class TestControlCenter(FrappeTestCase):
    def setUp(self):
        self.addCleanup(site_content.clear_payload)
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        control_center.ensure_sections()

    def _as(self, role, user_type="System User"):
        frappe.set_user("Administrator")
        frappe.set_user(frappe.get_doc({
            "doctype": "User", "email": f"control-{frappe.generate_hash(length=10)}@example.test", "first_name": "Control",
            "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}]}).insert(ignore_permissions=True).name)

    def _set(self, section, **values):
        doc = frappe.get_doc(control_center.DOCTYPE)
        next(row for row in doc.sections if row.section == section).update(
            {"status": "Under Maintenance", "closing_reason": "Internal upgrade", **values})
        return doc.save()

    def _send(self, request_type):
        return requests.create_service_request(request_type=request_type, subject="Synthetic", contact_name="Test",
                                               contact_email="synthetic@example.test", contact_data_consent=1)

    def test_a_closed_section_refuses_new_work_until_it_reopens(self):
        self._as("EGID Owner")
        self._set("Services", reopens_on=add_to_date(now_datetime(), hours=2), message_ar="نرجع قريبًا")
        row = next(row for row in get_content()["closed"] if row["section"] == "Services")
        self.assertEqual(row["message_ar"], "نرجع قريبًا")
        self.assertGreater(row["reopens_at"], 1_700_000_000_000)
        self.assertNotIn("Internal upgrade", frappe.as_json(get_content()))
        self._as("EGID Client", "Website User")
        with self.assertRaisesRegex(frappe.ValidationError, "closed for maintenance|تحت الصيانة"):
            self._send("Service Request")
        self._send("Consultation")
        self._send("Complaint")
        frappe.db.set_value("EGID Section Control", {"parent": control_center.DOCTYPE, "section": "Services"},
                            "reopens_on", add_to_date(now_datetime(), minutes=-1))
        with self.assertRaisesRegex(frappe.ValidationError, "closed for maintenance|تحت الصيانة"):
            self._send("Service Request")
        # The copy for visitors was made before the time passed.
        with patch.object(control_center, "now_datetime", lambda: add_to_date(now_datetime(), hours=3)):
            row = next(row for row in get_content()["closed"] if row["section"] == "Services")
        self.assertEqual((row["reopens_at"], row["reopens_on"]), (None, None))
        self._as("EGID Owner")
        self._set("Services", status="Open", closing_reason="Ready")
        self._as("EGID Client", "Website User")
        self._send("Service Request")

    def test_closing_the_whole_site_keeps_complaints_and_personal_data_requests(self):
        for role in ("EGID Project Manager", "System Manager"):
            self._as(role)
            self.assertRaises(frappe.PermissionError, self._set, "Whole Site")
        self._as("EGID Owner")
        self._set("Whole Site")
        self._as("EGID Client", "Website User")
        self.assertRaises(frappe.ValidationError, self._send, "Consultation")
        self._send("Complaint")
        self._send("Personal Data Request")

    def test_a_reason_and_a_future_time_are_required(self):
        self._as("EGID Owner")
        self.assertRaises(frappe.ValidationError, self._set, "Supply", closing_reason=" ")
        self.assertRaises(frappe.ValidationError, self._set, "Supply", reopens_on=add_to_date(now_datetime(), hours=-1))
        doc = frappe.get_doc(control_center.DOCTYPE)
        doc.sections = doc.sections[1:]
        self.assertRaises(frappe.ValidationError, doc.save)

    def test_only_content_editors_may_close_and_the_step_is_logged(self):
        for role in ("EGID Finance Officer", "EGID Verification Officer", "EGID Read Only Auditor"):
            self._as(role)
            self.assertRaises(frappe.PermissionError, self._set, "Rooms")
        self._as("EGID Owner")
        self._set("Rooms")
        log = frappe.get_last_doc("EGID Governance Log", {"record_type": control_center.DOCTYPE})
        self.assertIn("Under Maintenance", log.changes)
        self.assertEqual(log.user, frappe.session.user)
