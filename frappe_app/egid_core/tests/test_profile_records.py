import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDProfileRecords(FrappeTestCase):
    def test_investor_capacity_range_is_validated(self):
        doc = frappe.get_doc({
            "doctype": "Investor Profile",
            "investor_name": "Synthetic investor",
            "investor_type": "Individual",
            "investment_capacity_min": 500000,
            "investment_capacity_max": 100000,
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)

    def test_provider_requires_egid_review_before_approval(self):
        doc = frappe.get_doc({
            "doctype": "Expert Provider",
            "provider_name": "Synthetic engineering office",
            "provider_type": "Engineering Firm",
            "service_category": "Engineering",
            "approval_status": "Approved",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)
