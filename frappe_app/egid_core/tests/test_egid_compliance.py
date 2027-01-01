from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDCompliance(FrappeTestCase):
    def test_license_compliance_doctype_and_governance_fields_exist(self):
        self.assertTrue(frappe.db.exists("DocType", "EGID License Compliance Record"))
        meta = frappe.get_meta("EGID License Compliance Record")
        for fieldname in (
            "license_subject", "license_type", "authority", "service_request",
            "industrial_asset", "project_reference", "responsibility",
            "responsible_user", "external_agreement_signed", "external_agreement_file",
            "external_agreement_reference", "external_agreement_signed_on",
            "requirement_status", "status", "stage",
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
        doc = frappe.get_doc({
            "doctype": "EGID License Compliance Record",
            "license_subject": "اختبار ترخيص",
            "license_type": "Industrial Operating License",
            "authority": "جهة اختبار",
            "responsibility": "EGID",
            "requirement_status": "Required",
            "status": "Approved",
        })
        doc._doc_before_save = frappe.copy_doc(doc)
        doc._doc_before_save.status = "Under Review"
        with (
            patch.dict(frappe.session, {"user": "independent-verifier@example.test"}),
            patch.dict(frappe.flags, {"egid_license_workflow_action": True}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Verification Officer"}),
        ):
            with self.assertRaises(frappe.ValidationError):
                doc.validate()

    def test_project_manager_cannot_create_preapproved_license_record(self):
        from egid_core.egid_compliance.doctype.egid_license_compliance_record.egid_license_compliance_record import (
            EGIDLicenseComplianceRecord,
        )
        doc = frappe.get_doc({
            "doctype": "EGID License Compliance Record",
            "license_subject": "Pre-approved license attempt",
            "license_type": "Industrial Operating License",
            "authority": "Test authority",
            "responsibility": "EGID",
            "requirement_status": "Required",
            "status": "Approved",
        })
        with (
            patch.dict(frappe.session, {"user": "project-manager-license@example.test"}),
            patch("egid_core.security.frappe.get_roles", return_value={"EGID Project Manager"}),
            patch("egid_core.security.frappe.log_error"),
            patch("egid_core.security.frappe.logger"),
        ):
            with self.assertRaises(frappe.PermissionError):
                doc.validate()

    def test_direct_license_status_change_is_denied_outside_workflow_api(self):
        from egid_core.egid_compliance.doctype.egid_license_compliance_record.egid_license_compliance_record import (
            EGIDLicenseComplianceRecord,
        )
        doc = frappe.get_doc({
            "doctype": "EGID License Compliance Record",
            "license_subject": "Test license",
            "license_type": "Industrial Operating License",
            "authority": "Test authority",
            "responsibility": "EGID",
            "requirement_status": "Required",
            "status": "Approved",
        })
        doc.is_new = lambda: False
        doc.get_doc_before_save = lambda: frappe._dict(status="Submitted")
        with self.assertRaises(frappe.PermissionError):
            doc.validate()

    def test_project_manager_cannot_approve_license_even_with_system_manager_role(self):
        from egid_core.api.v1 import compliance
        with (
            patch.dict(frappe.session, {"user": "system-compliance@example.test"}),
            patch("egid_core.api.v1.compliance.frappe.get_roles",
                  return_value={"System Manager", "EGID Project Manager"}),
            patch("egid_core.api.v1.compliance.frappe.log_error"),
            patch("egid_core.api.v1.compliance.frappe.logger"),
            patch("egid_core.api.v1.compliance.frappe.throw", side_effect=frappe.PermissionError),
            patch("egid_core.api.v1.compliance.frappe.get_doc") as get_doc,
        ):
            with self.assertRaises(frappe.PermissionError):
                compliance.transition_license_compliance_record("LIC-1", "Approved")
        get_doc.assert_not_called()

    def test_compliance_workflow_rejects_invalid_requirement_state(self):
        from egid_core.egid_compliance.doctype.egid_license_compliance_record.egid_license_compliance_record import (
            EGIDLicenseComplianceRecord,
        )
        doc = frappe.get_doc({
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

    def test_the_licence_type_comes_from_the_managed_list(self):
        from egid_core.classification import find, set_licence_type

        def record(**values):
            return frappe.get_doc({"doctype": "EGID License Compliance Record", "license_subject": "Test", **values})

        # A record that gives only the older name is matched to the list.
        doc = record(license_type="Building Permit")
        set_licence_type(doc)
        self.assertEqual(doc.license_class, find("Licence Type", "Building Permit").name)
        # A type that staff add works at once.
        with patch("egid_core.egid_core.doctype.egid_classification.egid_classification.require_content_editor"):
            added = frappe.get_doc({"doctype": "EGID Classification", "kind": "Licence Type", "title_ar": "ترخيص تجريبي", "title_en": "Demo Licence", "enabled": 1}).insert()
            doc = record(license_class=added.name)
            set_licence_type(doc)
            self.assertEqual((doc.license_type, doc.other_license_type), ("Other", "ترخيص تجريبي"))
            added.enabled = 0
            added.save()
        wrong = frappe.db.get_value("EGID Classification", {"kind": "Governorate"})
        for values in ({"license_class": added.name}, {"license_class": wrong}, {}):
            with self.assertRaises(frappe.ValidationError):
                set_licence_type(record(**values))

    def test_licence_types_stay_out_of_the_public_lists(self):
        from egid_core.site_content import build_payload

        self.assertNotIn("Licence Type", {row["kind"] for row in build_payload()["classification"]})
