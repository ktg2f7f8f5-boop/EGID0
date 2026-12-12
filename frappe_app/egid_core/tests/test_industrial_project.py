import frappe
from frappe.tests.utils import FrappeTestCase


class TestIndustrialProject(FrappeTestCase):
    def test_rejects_negative_budget(self):
        doc = frappe.get_doc({
            "doctype": "Industrial Project",
            "project_title": "Synthetic project",
            "client_name": "Synthetic investor",
            "industry": "Food processing",
            "city": "Test City",
            "estimated_budget": -1,
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)

    def test_operational_project_requires_actual_date(self):
        doc = frappe.get_doc({
            "doctype": "Industrial Project",
            "project_title": "Synthetic project",
            "client_name": "Synthetic investor",
            "industry": "Food processing",
            "city": "Test City",
            "lifecycle_status": "Operational",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)
