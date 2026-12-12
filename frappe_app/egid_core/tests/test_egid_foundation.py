import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDFoundation(FrappeTestCase):
    def test_core_doctypes_are_installed(self):
        self.assertTrue(frappe.db.exists("DocType", "EGID Industrial Asset"))
        self.assertTrue(frappe.db.exists("DocType", "EGID Asset Inquiry"))
        for doctype in (
            "EGID Brokerage Mandate", "EGID Brokerage Viewing",
            "EGID Brokerage Offer", "EGID Brokerage Deal",
            "EGID Brokerage Commission", "EGID Brokerage Payment Receipt",
        ):
            self.assertTrue(frappe.db.exists("DocType", doctype), doctype)

    def test_operational_roles_are_provisioned(self):
        for role in (
            "EGID Client",
            "EGID Verification Officer",
            "EGID Brokerage Officer",
            "EGID Finance Officer",
            "EGID Read Only Auditor",
            "EGID AI Operations Manager",
            "EGID AI Agent Supervisor",
        ):
            self.assertTrue(frappe.db.exists("Role", role), role)

    def test_internal_asset_notes_are_restricted(self):
        field = frappe.get_meta("EGID Industrial Asset").get_field("internal_notes")
        self.assertIsNotNone(field)
        self.assertEqual(field.permlevel, 1)

    def test_customer_inquiry_does_not_grant_client_read_access(self):
        meta = frappe.get_meta("EGID Asset Inquiry")
        client_permissions = [p for p in meta.permissions if p.role == "EGID Client"]
        self.assertTrue(client_permissions)
        self.assertTrue(all(not p.read and not p.write for p in client_permissions))

