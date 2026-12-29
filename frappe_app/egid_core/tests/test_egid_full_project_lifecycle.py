"""End-to-end lifecycle tests using real Frappe documents in the disposable test site.

These tests intentionally exercise the public/staff APIs against MariaDB rather
than mocking the domain workflow. FrappeTestCase rolls the transaction back.
"""
import frappe
from frappe.tests.utils import FrappeTestCase
from egid_core.tests.asset_approval import approve
from egid_core.tests.owners import one_owner


class TestEGIDFullProjectLifecycle(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")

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

    def _make_staff_user(self, email, first_name, role):
        """Create and verify staff fixtures under Administrator, independent of the test actor."""
        original_user = frappe.session.user
        try:
            frappe.set_user("Administrator")
            if not frappe.db.exists("User", email):
                user = frappe.get_doc({
                    "doctype": "User",
                    "email": email,
                    "first_name": first_name,
                    "enabled": 1,
                    "user_type": "System User",
                    "send_welcome_email": 0,
                    "roles": [{"role": role}],
                })
                user.insert(ignore_permissions=True)

            user = frappe.get_doc("User", email)
            if role not in {row.role for row in user.roles}:
                user.add_roles(role)
            frappe.clear_cache(user=email)
            if role not in set(frappe.get_roles(email)):
                raise AssertionError(f"The dedicated {role} role was not persisted.")
            return email
        finally:
            frappe.set_user(original_user)

    def _make_project_manager(self, suffix):
        return self._make_staff_user(
            f"egid-project-manager-{suffix}@example.test",
            f"EGID Project Manager {suffix}",
            "EGID Project Manager",
        )

    def _make_brokerage_officer(self, suffix):
        return self._make_staff_user(
            f"egid-brokerage-{suffix}@example.test",
            f"EGID Brokerage Officer {suffix}",
            "EGID Brokerage Officer",
        )

    def _make_system_manager(self, suffix):
        return self._make_staff_user(
            f"egid-mandate-approver-{suffix}@example.test",
            f"EGID Mandate Approver {suffix}",
            "System Manager",
        )

    def _make_verification_officer(self, suffix):
        return self._make_staff_user(
            f"egid-verification-{suffix}@example.test",
            f"EGID Verification Officer {suffix}",
            "EGID Verification Officer",
        )

    def _make_finance_officer(self, suffix):
        return self._make_staff_user(
            f"egid-finance-{suffix}@example.test",
            f"EGID Finance {suffix}",
            "EGID Finance Officer",
        )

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
            self.assertTrue(service_request.consent_text)
            self.assertTrue(service_request.consent_purpose)

            # 2. A dedicated Project Manager converts the request into one canonical project.
            project_manager_email = self._make_project_manager(suffix)
            verification_email = self._make_verification_officer(suffix)
            frappe.set_user(project_manager_email)
            self.assertEqual(frappe.session.user, project_manager_email)
            project_manager_roles = set(frappe.get_roles())
            self.assertIn("EGID Project Manager", project_manager_roles)
            self.assertNotIn("EGID Finance Officer", project_manager_roles)
            self.assertTrue(
                frappe.has_permission("EGID License Compliance Record", "create", user=project_manager_email),
                f"Project Manager cannot create compliance records; effective roles={sorted(project_manager_roles)}",
            )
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
            self.assertEqual(project.references[0].reference_type, "EGID Service Request")
            self.assertEqual(project.references[0].reference_name, service_request.name)
            self.assertEqual(
                frappe.db.get_value("EGID Service Request", service_request.name, "project_reference"),
                project.name,
            )

            # Linking a second service request to an existing project must use
            # the dedicated Service Request project-link workflow flag.
            frappe.set_user(client_email)
            additional_request = requests.create_service_request(
                request_type="Industrial Opportunity",
                subject=f"طلب مرتبط إضافي {suffix}",
                contact_name="عميل اختبار دورة كاملة",
                contact_phone="01000000002",
                contact_email=client_email,
                contact_data_consent=1,
            )
            frappe.set_user(project_manager_email)
            projects.add_project_reference(
                project=project.name,
                reference_type="Service Request",
                reference_name=additional_request["name"],
                relationship="Supporting Record",
            )
            self.assertEqual(
                frappe.db.get_value(
                    "EGID Service Request", additional_request["name"], "project_reference"
                ),
                project.name,
            )
            self.assertFalse(frappe.flags.get("egid_service_request_project_link_action", False))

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
            # Compliance preparation is a Project Manager responsibility; execute it
            # under that dedicated actor rather than the customer session.
            frappe.set_user(project_manager_email)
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
                relationship="License / Approval",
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
            frappe.set_user(verification_email)
            completed_milestone = projects.update_egid_project_milestone(
                project=project.name,
                milestone=milestone_result["milestone"],
                status="Completed",
            )
            frappe.set_user(project_manager_email)
            self.assertEqual(completed_milestone["status"], "Completed")
            self.assertTrue(completed_milestone["completed_on"])
            self.assertEqual(completed_milestone["completed_by"], verification_email)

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

            # 6. Walk the canonical lifecycle forward through operation and expansion.
            for stage in (
                "Feasibility", "Site Selection", "Land / Facility Acquisition",
                "Licensing", "Design & Engineering", "Financing", "Procurement",
                "Construction & Installation", "Pre-Operation", "Operation", "Expansion",
            ):
                lifecycle_result = projects.transition_egid_project(
                    project=project.name,
                    project_stage=stage,
                    note="اجتياز مرحلة دورة الحياة: " + stage,
                )
                self.assertEqual(lifecycle_result["project_stage"], stage)

            project.reload()
            project.actual_completion_date = frappe.utils.nowdate()
            project.save()
            frappe.set_user(verification_email)
            completed = projects.transition_egid_project(
                project=project.name,
                project_status="Completed",
                note="اكتملت دورة المشروع بعد التشغيل والتوسع.",
            )
            frappe.set_user(project_manager_email)
            self.assertEqual(completed["project_status"], "Completed")
            self.assertEqual(completed["project_stage"], "Closed")

            # 7. Internal activity remains outside the customer-facing portal.
            projects.add_egid_project_comment(
                project=project.name, content="ملاحظة داخلية سرية للاختبار."
            )
            frappe.db.set_value(
                "EGID Project", project.name, "internal_notes",
                "EGID_INTERNAL_ONLY_SENTINEL",
            )

            # 8. Customer portal exposes only the authenticated owner's request/project.
            frappe.set_user(client_email)
            portal = projects.get_my_egid_portal_overview()
            self.assertEqual(portal["scope"], "owner_only")
            self.assertEqual(portal["customer"], client_email)
            self.assertEqual(portal["total_requests"], 2)
            self.assertEqual(portal["total_projects"], 1)
            self.assertEqual(portal["projects"][0]["name"], project.name)
            self.assertTrue(portal["projects"][0]["milestones"])
            self.assertNotIn("internal_notes", portal["projects"][0])
            self.assertNotIn("EGID_INTERNAL_ONLY_SENTINEL", str(portal))

            # 9. Another authenticated customer must not see this customer's records.
            frappe.set_user(other_client_email)
            other_portal = projects.get_my_egid_portal_overview()
            self.assertEqual(other_portal["scope"], "owner_only")
            self.assertEqual(other_portal["total_requests"], 0)
            self.assertEqual(other_portal["total_projects"], 0)
            self.assertNotIn(project.name, str(other_portal))
        finally:
            frappe.set_user(original_user)


    def test_verified_asset_brokerage_deal_converts_to_project_and_snapshots_commission(self):
        from egid_core.api.v1 import assets, brokerage, projects

        original_user = frappe.session.user
        suffix = frappe.generate_hash(length=8)
        client_email = self._make_client("brokerage-" + suffix)

        try:
            # 1. Client submits an industrial asset; EGID alone verifies and publishes it.
            frappe.set_user(client_email)
            asset_result = assets.submit_asset(
                asset_title=f"مصنع جاهز للبيع - {suffix}",
                asset_type="Factory",
                city="العاشر من رمضان",
                governorate="الشرقية",
                industrial_zone="منطقة صناعية",
                area_sqm=1000,
                transaction_type="Sale",
                asking_price=5000000,
                currency="EGP",
                land_area_sqm=1000,
            )
            asset_name = asset_result["name"]
            self.assertEqual(asset_result["verification_status"], "Pending Review")
            self.assertEqual(asset_result["publication_status"], "Unpublished")

            verification_email = self._make_verification_officer(suffix)
            frappe.set_user(verification_email)
            assets.review_asset(asset=asset_name, decision="Verified", notes="مراجعة اختبارية.")
            approve(asset_name)
            assets.publish_asset(asset=asset_name)
            asset = frappe.get_doc("EGID Industrial Asset", asset_name)
            self.assertEqual(asset.verification_status, "Verified")
            self.assertEqual(asset.publication_status, "Published")

            # 2. Customer inquiry becomes a controlled brokerage case.
            frappe.set_user(client_email)
            inquiry_result = assets.submit_inquiry(
                asset=asset_name,
                subject=f"طلب شراء المصنع {suffix}",
                contact_name="عميل وساطة تجريبي",
                contact_phone="01000000002",
                contact_email=client_email,
                message="طلب معاينة وشراء.",
                contact_data_consent=1,
            )
            inquiry = frappe.get_doc("EGID Asset Inquiry", inquiry_result["name"])
            self.assertTrue(inquiry.contact_data_consent)
            self.assertTrue(inquiry.consent_text)
            self.assertTrue(inquiry.consent_timestamp)
            self.assertEqual(inquiry.privacy_policy_version, "2026-12-14")
            self.assertTrue(inquiry.consent_purpose)
            brokerage_email = self._make_brokerage_officer(suffix)
            mandate_approver_email = self._make_system_manager(suffix)
            frappe.set_user(brokerage_email)
            case = frappe.get_doc({
                "doctype": "EGID Brokerage Case",
                "subject": f"وساطة شراء مصنع {suffix}",
                "source_inquiry": inquiry_result["name"],
                "industrial_asset": asset_name,
                "client": client_email,
                "request_type": "Purchase",
                "status": "New",
            })
            case.insert()
            brokerage.qualify_brokerage_case(
                name=case.name, qualification_notes="تم التحقق من جدية الطلب والأصل."
            )
            self.assertEqual(
                frappe.db.get_value("EGID Brokerage Case", case.name, "status"), "Qualified"
            )

            # 3. Written mandate approval gates the offer and deal.
            mandate = frappe.get_doc({
                "doctype": "EGID Brokerage Mandate",
                "mandate_reference": f"MANDATE-{suffix}",
                "brokerage_case": case.name,
                "industrial_asset": asset_name,
                "client": client_email,
                "mandate_type": "Purchase",
                "exclusivity": "Non-exclusive",
                "commission_basis": "Percentage",
                "commission_payer": "Owner or Lessor", "disposal_right_checked": 1, "disposal_right_note": "Synthetic check",
                "commission_value": 2,
                "currency": "EGP",
                "start_date": frappe.utils.nowdate(),
                "end_date": frappe.utils.add_days(frappe.utils.nowdate(), 90),
                "status": "Draft",
            })
            mandate.insert()
            brokerage.submit_mandate(mandate.name)
            frappe.set_user(mandate_approver_email)
            brokerage.approve_mandate(mandate.name)
            frappe.set_user(brokerage_email)
            self.assertEqual(
                frappe.db.get_value("EGID Brokerage Mandate", mandate.name, "status"), "Active"
            )

            offer = frappe.get_doc({
                "doctype": "EGID Brokerage Offer",
                "offer_reference": f"OFFER-{suffix}",
                "brokerage_case": case.name,
                "mandate": mandate.name,
                "industrial_asset": asset_name,
                "submitted_by": client_email,
                "amount": 5000000,
                "currency": "EGP",
                "status": "Submitted",
            })
            offer.insert()
            brokerage.transition_offer(name=offer.name, status="Accepted")

            deal = frappe.get_doc({
                "doctype": "EGID Brokerage Deal",
                "deal_reference": f"DEAL-{suffix}",
                "brokerage_case": case.name,
                "mandate": mandate.name,
                "accepted_offer": offer.name,
                "industrial_asset": asset_name,
                "client": client_email,
                "agreed_amount": 5000000,
                "currency": "EGP",
                "status": "Pending",
            })
            deal.insert()
            from egid_core.tests.deals import paper, read_from_contract
            brokerage.complete_deal(
                name=deal.name, agreement_reference=f"SIGNED-AGREEMENT-{suffix}", contract_file=paper(deal.name)
            )
            self.assertEqual(
                frappe.db.get_value("EGID Brokerage Deal", deal.name, "status"), "Awaiting Contract Check"
            )
            with self.assertRaises(frappe.PermissionError):
                brokerage.confirm_deal(**read_from_contract(deal.name))
            # An import of a file and a job write records without a form. They complete nothing either.
            for label, place, flag, value in (("an import", frappe.flags, "in_import", True), ("a job", frappe.local, "job", frappe._dict(method="x"))):
                before = getattr(place, flag, None)
                setattr(place, flag, value)
                try:
                    with self.subTest(label), self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
                        written = frappe.get_doc("EGID Brokerage Deal", deal.name)
                        written.update({"status": "Completed", "confirmed_by": brokerage_email})
                        written.save()
                finally:
                    setattr(place, flag, before)
                self.assertEqual(frappe.db.get_value("EGID Brokerage Deal", deal.name, "status"), "Awaiting Contract Check")
            # The account of the owner is made by the administrator, and confirmed as the server does it.
            frappe.set_user("Administrator")
            owner_email = frappe.get_doc({"doctype": "User", "email": f"egid-owner-{suffix}@example.test", "first_name": "EGID Owner", "user_type": "System User",
                                          "send_welcome_email": 0, "roles": [{"role": "EGID Owner"}]}).insert(ignore_permissions=True).name
            one_owner(self, owner_email)
            frappe.set_user(owner_email)
            brokerage.confirm_deal(**read_from_contract(deal.name))
            frappe.set_user(brokerage_email)
            self.assertEqual(
                frappe.db.get_value("EGID Brokerage Deal", deal.name, "status"), "Completed"
            )
            self.assertEqual(
                frappe.db.get_value("EGID Brokerage Mandate", mandate.name, "status"), "Completed"
            )
            self.assertEqual(
                frappe.db.get_value("EGID Brokerage Case", case.name, "status"), "Won"
            )

            # 4. A completed brokerage deal converts to one canonical EGID project.
            project_manager_email = self._make_project_manager(suffix)
            frappe.set_user(project_manager_email)
            project_result = projects.create_project_from_brokerage_deal(
                brokerage_deal=deal.name,
                project_title=f"تطوير المصنع بعد الاستحواذ - {suffix}",
                project_type="Factory / Facility Development",
                project_summary="مشروع مشتق من صفقة وساطة مكتملة.",
            )
            project = frappe.get_doc("EGID Project", project_result["name"])
            self.assertEqual(project.client_user, client_email)
            self.assertEqual(project.project_status, "Draft")
            linked = {(row.reference_type, row.reference_name) for row in project.references}
            self.assertIn(("EGID Brokerage Deal", deal.name), linked)
            self.assertIn(("EGID Brokerage Case", case.name), linked)
            self.assertIn(("EGID Brokerage Mandate", mandate.name), linked)
            self.assertIn(("EGID Industrial Asset", asset_name), linked)
            with self.assertRaises(Exception):
                projects.create_project_from_brokerage_deal(
                    brokerage_deal=deal.name,
                    project_title=f"مشروع وساطة مكرر - {suffix}",
                    project_type="Factory / Facility Development",
                )

            # 5. Commission issuance belongs to a dedicated Finance Officer account,
            # never Administrator / EGID Owner or a dual-role owner account.
            finance_email = self._make_finance_officer(suffix)
            frappe.set_user(finance_email)
            self.assertEqual(frappe.session.user, finance_email)
            finance_roles = set(frappe.get_roles())
            self.assertIn("EGID Finance Officer", finance_roles)
            self.assertFalse(
                finance_roles.intersection({
                    "System Manager", "EGID Owner", "EGID Project Manager",
                    "EGID Verification Officer", "EGID Brokerage Officer",
                    "EGID Read Only Auditor",
                }),
                f"Finance test actor has conflicting effective roles: {sorted(finance_roles)}",
            )
            self.assertTrue(
                frappe.has_permission("EGID Brokerage Commission", "create", user=finance_email),
                f"Finance Officer cannot create commission records; effective roles={sorted(finance_roles)}",
            )
            commission = frappe.get_doc({
                "doctype": "EGID Brokerage Commission",
                "commission_reference": f"COMMISSION-{suffix}",
                "deal": deal.name,
                "currency": "EGP",
                "status": "Pending",
            })
            self.assertEqual(frappe.session.user, finance_email)
            self.assertTrue(
                frappe.has_permission(
                    "EGID Brokerage Commission", "create", doc=commission, user=finance_email
                ),
                "Finance Officer must retain document-level create permission for a new commission.",
            )
            commission.insert()
            self.assertEqual(float(commission.base_amount), 5000000.0)
            self.assertEqual(float(commission.commission_value_snapshot), 2.0)
            self.assertEqual(float(commission.commission_amount), 100000.0)
            # Accounting invoice creation is intentionally fail-closed until ERPNext
            # Company/Customer/tax/item/income-account configuration is validated.
            with self.assertRaises(Exception):
                brokerage.issue_commission_invoice(name=commission.name)
        finally:
            frappe.set_user(original_user)
