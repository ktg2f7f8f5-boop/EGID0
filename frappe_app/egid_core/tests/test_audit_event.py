import frappe
from frappe.tests.utils import FrappeTestCase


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
