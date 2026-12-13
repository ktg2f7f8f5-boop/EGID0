"""Focused runtime tests for EGID's vetted external-provider profile."""
import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDExpertProfile(FrappeTestCase):
    def test_new_profile_is_unapproved_and_not_public(self):
        doc = frappe.get_doc({
            "doctype": "EGID Expert Profile",
            "provider_name": "_Test EGID Expert",
            "provider_type": "Individual Expert",
            "service_category": "Engineering",
        })
        doc.insert(ignore_permissions=True)
        self.assertEqual(doc.approval_status, "Applied")
        self.assertFalse(doc.public_listing_enabled)
        self.assertFalse(doc.reviewed_by)
        self.assertFalse(doc.reviewed_on)

    def test_public_listing_requires_approval(self):
        doc = frappe.get_doc({
            "doctype": "EGID Expert Profile",
            "provider_name": "_Test EGID Expert Not Approved",
            "provider_type": "Consulting Office",
            "service_category": "Feasibility",
            "public_listing_enabled": 1,
        })
        with self.assertRaises(frappe.ValidationError):
            doc.insert(ignore_permissions=True)
