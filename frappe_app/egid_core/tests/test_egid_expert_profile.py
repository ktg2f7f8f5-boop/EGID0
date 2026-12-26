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

    def test_project_manager_cannot_certify_expert_profile(self):
        from unittest.mock import patch

        doc = frappe.get_doc({
            "doctype": "EGID Expert Profile",
            "provider_name": "_Test EGID Expert Approval Guard",
            "provider_type": "Individual Expert",
            "service_category": "Engineering",
            "approval_status": "Approved",
        })
        doc.is_new = lambda: False
        doc.get_doc_before_save = lambda: frappe._dict(approval_status="Applied")
        with (
            patch.dict(frappe.session, {"user": "project-manager-expert-review@example.test"}),
            patch("egid_core.egid_services.doctype.egid_expert_profile.egid_expert_profile.frappe.get_roles",
                  return_value={"EGID Project Manager"}),
            patch("egid_core.egid_services.doctype.egid_expert_profile.egid_expert_profile.frappe.log_error"),
            patch("egid_core.egid_services.doctype.egid_expert_profile.egid_expert_profile.frappe.logger"),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_system_manager_cannot_certify_expert_profile(self):
        from unittest.mock import patch

        doc = frappe.get_doc({
            "doctype": "EGID Expert Profile",
            "provider_name": "_Test EGID Expert System Manager Guard",
            "provider_type": "Individual Expert",
            "service_category": "Engineering",
            "approval_status": "Approved",
        })
        doc.is_new = lambda: False
        doc.get_doc_before_save = lambda: frappe._dict(approval_status="Applied")
        with (
            patch.dict(frappe.session, {"user": "system-manager-expert-review@example.test"}),
            patch("egid_core.egid_services.doctype.egid_expert_profile.egid_expert_profile.frappe.get_roles",
                  return_value={"System Manager", "EGID Verification Officer"}),
            patch("egid_core.egid_services.doctype.egid_expert_profile.egid_expert_profile.frappe.log_error"),
            patch("egid_core.egid_services.doctype.egid_expert_profile.egid_expert_profile.frappe.logger"),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_expert_profiles_are_retained_and_cannot_be_deleted(self):
        meta = frappe.get_meta("EGID Expert Profile")
        self.assertFalse(any(permission.delete for permission in meta.permissions))
        doc = frappe.get_doc({
            "doctype": "EGID Expert Profile",
            "provider_name": "_Test EGID Expert Retention",
            "provider_type": "Individual Expert",
            "service_category": "Engineering",
        })
        with self.assertRaises(frappe.PermissionError):
            doc.on_trash()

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
