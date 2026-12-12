"""End-to-end lifecycle tests using real Frappe documents in the disposable test site.

These tests intentionally exercise the public/staff APIs against MariaDB rather
than mocking the domain workflow. FrappeTestCase rolls the transaction back.
"""
import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDFullProjectLifecycle(FrappeTestCase):
    def _make_client(self, suffix):
        email = f"egid-cycle-{suffix}@example.test"
        if not frappe.db.exists("User", email):
            user = frappe.get_doc({
                "doctype": "User",
                "email": email,
                "first_name": f"EGID Cycle {suffix}",
                "enabled": 1,
                "user_type": "Website User",
                "send_welcome_email": 0,
                "roles": [{"role": "EGID Client"}],
            })
            user.insert(ignore_permissions=True)
        return email

    def test_client_request_to_project_licensing_milestone_and_owner_portal(self):
        from egid_core.api.v1 import requests, projects, compliance

        original_user = frappe.session.user
        suffix = frappe.generate_hash(length=8)
        client_email = self._make_client(suffix)
        other_client_email = self._make_client(suffix + "-other")

        try:
            # 1. Authenticated customer submits a consent-backed industrial opportunity.
            frappe.set_user(client_email)
            request_result = requests.create_service_request(
                request_type="Industrial Opportunity",
                subject=f"إنشاء مصنع تجريبي {suffix}",
                contact_name="عميل اختبار دورة كاملة",
                contact_phone="01000000001",
                contact_email=client_email,
                company_name=f"شركة اختبار {suffix}",
                preferred_channel="Phone",
                preferred_contact_window="Flexible",
                request_details="إنشاء مصنع للصناعات الغذائية؛ اختبار دورة EGID.",
                contact_data_consent=1,
            )
            service_request = frappe.get_doc("EGID Service Request", request_result["name"])
            self.assertEqual(service_request.status, "Received")
            self.assertEqual(service_request.requested_by, client_email)
            self.assertTrue(service_request.contact_data_consent)
            self.assertTrue(service_request.consent_timestamp)
            self.assertTrue(service_request.privacy_policy_version)

            # 2. Project manager converts the request into one canonical project.
            frappe.set_user("Administrator")
            project_result = projects.create_project_from_service_request(
                service_request=service_request.name,
                project_title=f"مصنع تجريبي - {suffix}",
                project_type="New Industrial Establishment",
                project_summary="مشروع اختبار دورة كاملة من الطلب حتى التشغيل.",
            )
            project = frappe.get_doc("EGID Project", project_result["name"])
            self.assertEqual(project.client_user, client_email)
            self.assertEqual(project.project_status, "Draft")
            self.assertEqual(project.project_stage, "Opportunity")
            self.assertEqual(project.references[0].reference_type, "Service Request")
            self.assertEqual(project.references[0].reference_name, service_request.name)
            self.assertEqual(
                frappe.db.get_value("EGID Service Request", service_request.name, "project_reference"),
                project.name,
            )

            # Duplicate conversion must fail closed and must not create another project.
            with self.assertRaises(Exception):
                projects.create_project_from_service_request(
                    service_request=service_request.name,
                    project_title=f"مشروع مكرر - {suffix}",
                    project_type="New Industrial Establishment",
                )
            self.assertEqual(
                frappe.db.count("EGID Project", {"client_user": client_email}), 1
            )

            # 3. Project lifecycle and licensing/compliance record are linked.
            compliance_result = compliance.create_license_compliance_record(
                license_subject=f"ترخيص تشغيل مصنع {suffix}",
                license_type="Industrial Operating License",
                authority="جهة اختبار - مصر",
                responsibility="EGID",
                requirement_status="Required",
                facility_activity="Food Manufacturing",
                stage="Pre-Feasibility",
                estimated_cost=25000,
                currency="EGP",
            )
            license_record = frappe.get_doc(
                "EGID License Compliance Record", compliance_result["name"]
            )
            projects.add_project_reference(
                project=project.name,
                reference_type="License Compliance Record",
                reference_name=license_record.name,
                relationship="Required License",
            )
            self.assertEqual(
                frappe.db.get_value(
                    "EGID License Compliance Record", license_record.name, "project_reference"
                ),
                project.name,
            )
            compliance.transition_license_compliance_record(
                name=license_record.name, status="Preparing",
                note="تم تجهيز قائمة المستندات المطلوبة.",
            )
            compliance.transition_license_compliance_record(
                name=license_record.name, status="Submitted",
                application_reference=f"EGID-TEST-{suffix}",
            )
            compliance.transition_license_compliance_record(
                name=license_record.name, status="Under Review",
            )
            self.assertEqual(
                frappe.db.get_value("EGID License Compliance Record", license_record.name, "status"),
                "Under Review",
            )

            # 4. Milestones are accountable and use the allowed forward-only status flow.
            milestone_result = projects.add_egid_project_milestone(
                project=project.name,
                milestone_title="اعتماد دراسة ما قبل الجدوى",
                lifecycle_stage="Opportunity",
                milestone_note="معلم اختباري موثق.",
            )
            projects.update_egid_project_milestone(
                project=project.name,
                milestone=milestone_result["milestone"],
                status="In Progress",
            )
            completed_milestone = projects.update_egid_project_milestone(
                project=project.name,
                milestone=milestone_result["milestone"],
                status="Completed",
            )
            self.assertEqual(completed_milestone["status"], "Completed")
            self.assertTrue(completed_milestone["completed_on"])

            # 5. Move the project forward; backwards movement is prohibited.
            projects.transition_egid_project(
                project=project.name, project_status="Under Review",
                note="مراجعة داخلية مكتملة.",
            )
            projects.transition_egid_project(
                project=project.name, project_status="Active",
                project_stage="Pre-Feasibility",
                note="بدء مرحلة ما قبل الجدوى.",
            )
            with self.assertRaises(Exception):
                projects.transition_egid_project(
                    project=project.name, project_stage="Opportunity",
                )

            # 6. Internal activity remains outside the customer-facing portal.
            projects.add_egid_project_comment(
                project=project.name, content="ملاحظة داخلية سرية للاختبار."
            )
            frappe.db.set_value(
                "EGID Project", project.name, "internal_notes",
                "EGID_INTERNAL_ONLY_SENTINEL",
            )

            # 7. Customer portal exposes only the authenticated owner's request/project.
            frappe.set_user(client_email)
            portal = projects.get_my_egid_portal_overview()
            self.assertEqual(portal["scope"], "owner_only")
            self.assertEqual(portal["customer"], client_email)
            self.assertEqual(portal["total_requests"], 1)
            self.assertEqual(portal["total_projects"], 1)
            self.assertEqual(portal["projects"][0]["name"], project.name)
            self.assertTrue(portal["projects"][0]["milestones"])
            self.assertNotIn("internal_notes", portal["projects"][0])
            self.assertNotIn("EGID_INTERNAL_ONLY_SENTINEL", str(portal))

            # Another authenticated customer must not see this customer's records.
            frappe.set_user(other_client_email)
            other_portal = projects.get_my_egid_portal_overview()
            self.assertEqual(other_portal["scope"], "owner_only")
            self.assertEqual(other_portal["total_requests"], 0)
            self.assertEqual(other_portal["total_projects"], 0)
            self.assertNotIn(project.name, str(other_portal))
        finally:
            frappe.set_user(original_user)
