import frappe
from frappe.tests.utils import FrappeTestCase


class TestFrappeCRMIntegration(FrappeTestCase):
    """Compatibility smoke tests for the pinned Frappe CRM v16 app."""

    def test_crm_app_is_installed(self):
        self.assertIn("crm", frappe.get_installed_apps())

    def test_core_crm_doctypes_and_fields_exist(self):
        expected = {
            "CRM Lead": ("first_name", "email", "mobile_no", "organization", "status", "lead_owner"),
            "CRM Deal": ("organization", "deal_owner", "status"),
            "CRM Organization": ("organization_name",),
        }
        for doctype, fields in expected.items():
            self.assertTrue(frappe.db.exists("DocType", doctype), f"Missing DocType: {doctype}")
            meta = frappe.get_meta(doctype)
            for fieldname in fields:
                self.assertTrue(meta.has_field(fieldname), f"{doctype} is missing field {fieldname}")

    def test_lead_validation_generates_name_and_title(self):
        lead = frappe.new_doc("CRM Lead")
        lead.update(
            {
                "first_name": "EGID Synthetic",
                "last_name": "Industrial Investor",
                "email": "egid.crm.integration@example.com",
                "organization": "EGID Synthetic Industrial Co",
                "status": "New",
            }
        )
        lead.validate()
        self.assertEqual(lead.lead_name, "EGID Synthetic Industrial Investor")
        self.assertEqual(lead.title, "EGID Synthetic Industrial Co")
