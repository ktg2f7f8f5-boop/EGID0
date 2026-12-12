import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.doctype.audit_event.audit_event import record_audit_event


class TestAuditEventProtection(FrappeTestCase):
    def test_direct_audit_event_insert_is_rejected(self):
        doc = frappe.get_doc({
            "doctype": "Audit Event",
            "event_time": frappe.utils.now_datetime(),
            "actor": frappe.session.user,
            "action": "TEST",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)

    def test_audit_event_cannot_be_modified_even_with_permission_bypass(self):
        doc = record_audit_event(
            event_time=frappe.utils.now_datetime(),
            actor=frappe.session.user,
            action="TEST_APPEND_ONLY",
            summary="Original immutable summary",
        )
        doc.summary = "Tampered summary"
        with self.assertRaises(frappe.ValidationError):
            doc.save(ignore_permissions=True)

    def test_audit_event_cannot_be_deleted_even_with_permission_bypass(self):
        doc = record_audit_event(
            event_time=frappe.utils.now_datetime(),
            actor=frappe.session.user,
            action="TEST_APPEND_ONLY_DELETE",
        )
        with self.assertRaises(frappe.ValidationError):
            doc.delete(ignore_permissions=True)
