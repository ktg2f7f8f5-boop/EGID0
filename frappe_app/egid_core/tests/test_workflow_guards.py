import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDWorkflowGuards(FrappeTestCase):
    def test_property_cannot_be_published_without_egid_verification(self):
        doc = frappe.get_doc({
            "doctype": "Industrial Property",
            "property_title": "Synthetic test property",
            "property_type": "Factory",
            "city": "Test City",
            "area_sqm": 1000,
            "publication_status": "Published",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)

    def test_property_rejects_non_positive_area(self):
        doc = frappe.get_doc({
            "doctype": "Industrial Property",
            "property_title": "Synthetic test property",
            "property_type": "Factory",
            "city": "Test City",
            "area_sqm": 0,
            "publication_status": "Draft",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)

    def test_service_request_requires_closure_summary(self):
        doc = frappe.get_doc({
            "doctype": "Service Request",
            "subject": "Synthetic test request",
            "request_type": "Property Search",
            "requester_name": "Synthetic User",
            "requester_contact": "test@example.invalid",
            "status": "Closed",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)
