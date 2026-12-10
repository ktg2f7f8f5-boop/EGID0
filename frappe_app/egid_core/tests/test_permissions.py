import frappe
from frappe.tests.utils import FrappeTestCase
from egid_core.permissions import industrial_property_has_permission, service_request_has_permission, audit_event_has_permission


class TestEGIDPermissions(FrappeTestCase):
    def test_brokerage_cannot_edit_property(self):
        doc = frappe._dict(publication_status="Published")
        original = frappe.get_roles
        try:
            frappe.get_roles = lambda user=None: ["EGID Brokerage"]
            self.assertFalse(industrial_property_has_permission(doc, "broker@example.invalid", "write"))
        finally:
            frappe.get_roles = original

    def test_brokerage_reads_only_published_property(self):
        doc = frappe._dict(publication_status="Draft")
        original = frappe.get_roles
        try:
            frappe.get_roles = lambda user=None: ["EGID Brokerage"]
            self.assertFalse(industrial_property_has_permission(doc, "broker@example.invalid", "read"))
            doc.publication_status = "Published"
            self.assertTrue(industrial_property_has_permission(doc, "broker@example.invalid", "read"))
        finally:
            frappe.get_roles = original

    def test_finance_is_read_only_for_requests(self):
        doc = frappe._dict()
        original = frappe.get_roles
        try:
            frappe.get_roles = lambda user=None: ["EGID Finance"]
            self.assertFalse(service_request_has_permission(doc, "finance@example.invalid", "read"))
            self.assertFalse(service_request_has_permission(doc, "finance@example.invalid", "write"))
        finally:
            frappe.get_roles = original

    def test_expert_manager_is_read_only_outside_expert_provider_records(self):
        # The role is authorized to manage Expert Provider records only.
        # DocType grants must not contradict the server-side permission hooks.
        for doctype in ("Organization", "Investor Profile", "Project Phase", "Project Task"):
            permissions = frappe.get_meta(doctype).permissions
            grants = [row for row in permissions if row.role == "EGID Expert Manager" and row.permlevel == 0]
            self.assertTrue(grants, doctype + " must define an explicit Expert Manager grant")
            self.assertTrue(all(not row.write and not row.create and not row.delete for row in grants), doctype)

    def test_audit_events_are_read_only(self):
        doc = frappe._dict()
        original = frappe.get_roles
        try:
            frappe.get_roles = lambda user=None: ["EGID Operations"]
            self.assertTrue(audit_event_has_permission(doc, "ops@example.invalid", "read"))
            self.assertFalse(audit_event_has_permission(doc, "ops@example.invalid", "write"))
            self.assertFalse(audit_event_has_permission(doc, "ops@example.invalid", "delete"))
        finally:
            frappe.get_roles = original


    def test_booking_and_payment_internal_notes_are_restricted_to_staff(self):
        for doctype, fieldname in (
            ("Consultation Booking", "internal_notes"),
            ("Payment Reference", "review_notes"),
        ):
            field = frappe.get_meta(doctype).get_field(fieldname)
            self.assertEqual(field.permlevel, 1)
            customer_grants = frappe.get_all(
                "DocPerm",
                filters={"parent": doctype, "role": "EGID Customer", "permlevel": 1},
                fields=["read", "write"],
            )
            self.assertFalse(customer_grants)
            for role in ("EGID Operations", "EGID Finance"):
                grants = frappe.get_all(
                    "DocPerm",
                    filters={"parent": doctype, "role": role, "permlevel": 1},
                    fields=["read", "write"],
                )
                self.assertTrue(grants, f"{role} must have explicit level-1 access to {doctype}")
                self.assertEqual(grants[0].read, 1)
                self.assertEqual(grants[0].write, 1)
