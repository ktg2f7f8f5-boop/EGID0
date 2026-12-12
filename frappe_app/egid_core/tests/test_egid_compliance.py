import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDCompliance(FrappeTestCase):
    def test_license_compliance_doctype_and_governance_fields_exist(self):
        self.assertTrue(frappe.db.exists("DocType", "EGID License Compliance Record"))
        meta = frappe.get_meta("EGID License Compliance Record")
        for fieldname in (
            "license_subject", "license_type", "authority", "service_request",
            "industrial_asset", "project_reference", "responsibility",
            "responsible_user", "external_agreement_signed", "external_agreement_file",\n            "external_agreement_reference", "external_agreement_signed_on",\n            "requirement_status", "status", "stage",
            "target_submission_date", "submitted_on", "decision_date",
            "expiry_date", "next_action_date", "estimated_cost",
            "confirmed_cost", "application_reference", "decision_document",
            "cost_confirmation_file", "supporting_documents",
            "created_by_user", "last_reviewed_by", "last_reviewed_on",
        ):
            self.assertIsNotNone(meta.get_field(fieldname), fieldname)
        self.assertEqual(meta.get_field("internal_notes").permlevel, 1)

    def test_compliance_workflow_apis_are_post_only(self):
        for method in (
            "create_license_compliance_record",
            "transition_license_compliance_record",
            "assign_compliance_responsibility",
        ):
            fn = frappe.get_attr(f"egid_core.api.v1.compliance.{method}")
            self.assertTrue(callable(fn), method)
            allowed = frappe.allowed_http_methods_for_whitelisted_func.get(fn)
            self.assertIsNotNone(allowed, method)
            self.assertEqual(set(allowed), {"POST"}, method)

    def test_approval_requires_decision_evidence(self):
        from egid_core.egid_compliance.doctype.egid_license_compliance_record.egid_license_compliance_record import (
            EGIDLicenseComplianceRecord,
        )
        doc = EGIDLicenseComplianceRecord({
            "doctype": "EGID License Compliance Record",
            "license_subject": "اختبار ترخيص",
            "license_type": "Industrial Operating License",
            "authority": "جهة اختبار",
            "responsibility": "EGID",
            "requirement_status": "Required",
            "status": "Approved",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_compliance_workflow_rejects_invalid_requirement_state(self):
        from egid_core.egid_compliance.doctype.egid_license_compliance_record.egid_license_compliance_record import (
            EGIDLicenseComplianceRecord,
        )
        doc = EGIDLicenseComplianceRecord({
            "doctype": "EGID License Compliance Record",
            "license_subject": "اختبار متطلب مؤجل",
            "license_type": "Environmental Approval",
            "authority": "جهة اختبار",
            "responsibility": "Deferred / Not Required",
            "requirement_status": "Deferred",
            "status": "Identified",
        })
        with self.assertRaises(frappe.ValidationError):
            doc.validate()
