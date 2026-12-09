import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDProjectDelivery(FrappeTestCase):
    def setUp(self):
        super().setUp()
        self.project = frappe.get_doc({
            "doctype": "Industrial Project",
            "project_title": "Synthetic project for phase tests",
            "client_name": "Synthetic investor",
            "industry": "Food processing",
            "city": "Test City",
        }).insert(ignore_permissions=True)

    def test_completed_phase_requires_full_progress(self):
        doc = frappe.get_doc({
            "doctype": "Project Phase",
            "phase_title": "Synthetic phase",
            "project": self.project.name,
            "sequence": 1,
            "status": "Completed",
            "progress_percent": 75,
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)

    def test_task_completion_requires_note(self):
        doc = frappe.get_doc({
            "doctype": "Project Task",
            "task_title": "Synthetic task",
            "project": self.project.name,
            "status": "Completed",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)
