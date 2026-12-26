from unittest.mock import Mock, patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDFinanceApprovalGate(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")

    def test_service_request_owner_approval_audit_fields_are_owner_scoped(self):
        meta = frappe.get_meta("EGID Service Request")
        for fieldname in ("owner_approved_by", "owner_approved_on"):
            field = meta.get_field(fieldname)
            self.assertIsNotNone(field, fieldname)
            self.assertEqual(field.permlevel, 3)
            self.assertTrue(field.read_only)
        owner_permissions = [
            row for row in meta.permissions
            if row.role == "EGID Owner" and row.permlevel == 3
        ]
        self.assertTrue(owner_permissions)
        self.assertTrue(any(row.read for row in owner_permissions))
        self.assertFalse(any(row.write for row in owner_permissions))

    def test_project_manager_cannot_read_financial_fields(self):
        meta = frappe.get_meta("EGID Service Request")
        for fieldname in (
            "consultation_fee_amount", "consultation_amount_paid",
            "consultation_remaining_balance", "consultation_payment_status",
            "finance_review_status", "finance_reviewed_by",
        ):
            field = meta.get_field(fieldname)
            self.assertIsNotNone(field, fieldname)
            self.assertEqual(field.permlevel, 2, fieldname)
        project_manager_permissions = [
            row for row in meta.permissions
            if row.role == "EGID Project Manager" and row.permlevel == 2
        ]
        self.assertFalse(project_manager_permissions)

    def test_project_and_license_cost_fields_are_owner_finance_only(self):
        project = frappe.get_meta("EGID Project")
        for fieldname in ("estimated_investment", "currency"):
            field = project.get_field(fieldname)
            self.assertEqual(field.permlevel, 2, fieldname)
        project_finance = [p for p in project.permissions if p.role == "EGID Finance Officer" and p.permlevel == 2]
        project_owner = [p for p in project.permissions if p.role == "EGID Owner" and p.permlevel == 2]
        self.assertTrue(any(p.read and p.write for p in project_finance))
        self.assertTrue(any(p.read and not p.write for p in project_owner))
        self.assertFalse(any(p.role in {"System Manager", "EGID Project Manager", "EGID Verification Officer"} and p.permlevel == 2 for p in project.permissions))

        responsibility = frappe.get_meta("EGID Project Responsibility")
        for fieldname in ("estimated_cost", "approved_cost", "currency"):
            self.assertEqual(responsibility.get_field(fieldname).permlevel, 2, fieldname)

        license_meta = frappe.get_meta("EGID License Compliance Record")
        for fieldname in ("estimated_cost", "confirmed_cost", "currency", "cost_confirmation_file"):
            self.assertEqual(license_meta.get_field(fieldname).permlevel, 2, fieldname)
        restricted_license_roles = {"EGID Owner", "EGID Finance Officer"}
        self.assertFalse(
            any(permission.role in restricted_license_roles for permission in license_meta.permissions)
        )
        self.assertFalse(any(p.role in {"System Manager", "EGID Project Manager", "EGID Verification Officer", "EGID Read Only Auditor"} and p.permlevel == 2 for p in license_meta.permissions))
        self.assertIn(
            "egid_core.permissions.license_compliance_has_permission",
            frappe.get_hooks("has_permission").get("EGID License Compliance Record", []),
        )

    def test_finance_and_owner_retain_financial_field_read_access(self):
        meta = frappe.get_meta("EGID Service Request")
        level_two_readers = {
            row.role for row in meta.permissions
            if row.permlevel == 2 and row.read
        }
        self.assertIn("EGID Finance Officer", level_two_readers)
        self.assertIn("EGID Owner", level_two_readers)
        self.assertNotIn("System Manager", level_two_readers)
        self.assertNotIn("EGID Project Manager", level_two_readers)
        level_three_readers = {
            row.role for row in meta.permissions
            if row.permlevel == 3 and row.read
        }
        self.assertIn("EGID Finance Officer", level_three_readers)
        self.assertIn("EGID Owner", level_three_readers)
        self.assertNotIn("System Manager", level_three_readers)

    def test_owner_with_system_manager_role_cannot_create_consultation_settlement(self):
        from egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt import (
            EGIDConsultationPaymentReceipt,
        )
        receipt = frappe._dict(
            amount=100,
            confirmation_type="Manual Confirmation",
            confirmation_note="Verified manually",
            evidence_file=None,
            is_new=lambda: True,
        )
        with (
            patch("egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt.frappe.get_roles", return_value=["System Manager", "EGID Owner"]),
            patch("egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                EGIDConsultationPaymentReceipt.validate(receipt)

    def test_service_request_records_are_non_deletable(self):
        meta = frappe.get_meta("EGID Service Request")
        self.assertFalse(any(permission.delete for permission in meta.permissions))
        doc = frappe.get_doc({"doctype": "EGID Service Request"})
        with self.assertRaises(frappe.PermissionError):
            doc.on_trash()

    def test_system_manager_without_finance_cannot_create_consultation_settlement(self):
        from egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt import (
            EGIDConsultationPaymentReceipt,
        )
        receipt = frappe._dict(
            amount=100, confirmation_type="Manual Confirmation",
            confirmation_note="System Manager attempt", evidence_file=None,
            is_new=lambda: True,
        )
        with (
            patch("egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt.frappe.get_roles", return_value=["System Manager"]),
            patch("egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                EGIDConsultationPaymentReceipt.validate(receipt)

    def test_owner_with_finance_role_cannot_create_consultation_settlement(self):
        from egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt import (
            EGIDConsultationPaymentReceipt,
        )
        receipt = frappe._dict(
            amount=100, confirmation_type="Manual Confirmation",
            confirmation_note="Dual-role owner attempt", evidence_file=None,
            is_new=lambda: True,
        )
        with (
            patch("egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt.frappe.get_roles", return_value=["EGID Owner", "EGID Finance Officer"]),
            patch("egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt.frappe.throw", side_effect=frappe.PermissionError),
        ):
            with self.assertRaises(frappe.PermissionError):
                EGIDConsultationPaymentReceipt.validate(receipt)

    def test_consultation_receipt_permissions_are_owner_read_only_and_finance_operational(self):
        meta = frappe.get_meta("EGID Consultation Payment Receipt")
        finance_rows = [row for row in meta.permissions if row.role == "EGID Finance Officer"]
        owner_rows = [row for row in meta.permissions if row.role == "EGID Owner"]
        self.assertTrue(any(row.read and row.write and row.create for row in finance_rows))
        self.assertTrue(any(row.read for row in owner_rows))
        self.assertFalse(any(row.write or row.create or row.delete for row in owner_rows))
        self.assertFalse(any(row.role in {"System Manager", "EGID Read Only Auditor"} for row in meta.permissions))
        self.assertIn(
            "egid_core.permissions.egid_finance_record_has_permission",
            frappe.get_hooks("has_permission").get("EGID Consultation Payment Receipt", []),
        )

    def test_finance_rejection_requires_a_reason_before_locking_request(self):
        from egid_core.api.v1 import finance_approvals
        with (
            patch("egid_core.api.v1.finance_approvals._require_role", return_value="finance@example.test"),
            patch("egid_core.api.v1.finance_approvals.frappe.throw", side_effect=frappe.ValidationError),
            patch("egid_core.api.v1.finance_approvals._locked_request") as locked_request,
        ):
            with self.assertRaises(frappe.ValidationError):
                finance_approvals.finance_review_consultation_payment(
                    "REQ-REJECT-1", "Rejected", "   "
                )
        locked_request.assert_not_called()

    def test_owner_rejection_requires_a_reason_before_locking_request(self):
        from egid_core.api.v1 import finance_approvals
        with (
            patch("egid_core.api.v1.finance_approvals._require_role", return_value="owner@example.test"),
            patch("egid_core.api.v1.finance_approvals.frappe.throw", side_effect=frappe.ValidationError),
            patch("egid_core.api.v1.finance_approvals._locked_request") as locked_request,
        ):
            with self.assertRaises(frappe.ValidationError):
                finance_approvals.owner_approve_consultation_payment(
                    "REQ-REJECT-2", "Rejected", " "
                )
        locked_request.assert_not_called()

    def test_partial_payment_cannot_confirm_consultation_even_if_review_status_is_approved(self):
        from egid_core.api.v1 import requests
        doc = frappe._dict(
            name="SR-PARTIAL-1",
            request_type="Consultation",
            consultation_payment_status="Approved",
            consultation_payment_reviewed_by="finance@example.test",
            finance_review_status="Approved",
            consultation_fee_amount=1000,
            consultation_amount_paid=400,
            consultation_remaining_balance=600,
            requested_consultation_datetime="2098-04-15 10:00:00",
            consultation_event=None,
        )
        with (
            patch("egid_core.api.v1.requests._require_project_workflow_admin"),
            patch("egid_core.api.v1.requests._get_owned_consultation", return_value=doc),
            patch("egid_core.api.v1.requests.frappe.throw", side_effect=frappe.ValidationError),
            patch("egid_core.api.v1.requests._lock_consultation_days") as lock_days,
        ):
            with self.assertRaises(frappe.ValidationError):
                requests.confirm_consultation_appointment("SR-PARTIAL-1")
        lock_days.assert_not_called()

    def test_full_payment_without_finance_review_cannot_confirm_consultation(self):
        from egid_core.api.v1 import requests
        doc = frappe._dict(
            name="SR-UNREVIEWED-FULL-1",
            request_type="Consultation",
            consultation_payment_status="Paid",
            consultation_fee_amount=1000,
            consultation_amount_paid=1000,
            consultation_remaining_balance=0,
            consultation_payment_reviewed_by=None,
            finance_review_status="Pending Review",
            requested_consultation_datetime="2098-04-15 10:00:00",
            consultation_event=None,
        )
        with (
            patch("egid_core.api.v1.requests._require_project_workflow_admin"),
            patch("egid_core.api.v1.requests._get_owned_consultation", return_value=doc),
            patch("egid_core.api.v1.requests.frappe.throw", side_effect=frappe.ValidationError),
            patch("egid_core.api.v1.requests._lock_consultation_days") as lock_days,
        ):
            with self.assertRaises(frappe.ValidationError):
                requests.confirm_consultation_appointment("SR-UNREVIEWED-FULL-1")
        lock_days.assert_not_called()

    def test_new_settlement_invalidates_both_financial_disclosure_approvals(self):
        from egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt import (
            EGIDConsultationPaymentReceipt,
        )
        parent = frappe._dict(
            name="SR-SETTLEMENT-1",
            consultation_fee_amount=1000,
            consultation_amount_paid=400,
            consultation_remaining_balance=600,
            consultation_payment_status="Approved",
            consultation_payment_reviewed_by="finance@example.test",
            consultation_payment_reviewed_on="2026-12-14 10:00:00",
            consultation_payment_review_note="Old review",
            finance_review_status="Approved",
            finance_reviewed_by="finance@example.test",
            finance_reviewed_on="2026-12-14 10:00:00",
            finance_review_note="Old finance approval",
            owner_approval_status="Approved",
            owner_approved_by="owner@example.test",
            owner_approved_on="2026-12-14 11:00:00",
            owner_approval_note="Old owner approval",
            save=Mock(),
        )
        receipt = frappe._dict(
            service_request=parent.name,
            amount=100,
            recorded_by="finance@example.test",
            recorded_on="2026-12-14 12:00:00",
        )
        with (
            patch("egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt.frappe.get_doc", return_value=parent),
            patch("egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt.frappe.get_all", return_value=[frappe._dict(amount=500)]),
        ):
            EGIDConsultationPaymentReceipt.after_insert(receipt)

        self.assertEqual(parent.consultation_amount_paid, 500)
        self.assertEqual(parent.consultation_remaining_balance, 500)
        self.assertEqual(parent.consultation_payment_status, "Partially Paid")
        self.assertEqual(parent.finance_review_status, "Pending Review")
        self.assertIsNone(parent.finance_reviewed_by)
        self.assertEqual(parent.owner_approval_status, "Awaiting Finance Review")
        self.assertIsNone(parent.owner_approved_by)
        self.assertIsNone(parent.consultation_payment_reviewed_by)
        parent.save.assert_called_once_with(ignore_permissions=True)

    def test_owner_approval_requires_owner_role(self):
        from egid_core.api.v1 import finance_approvals
        with (
            patch.dict(frappe.session, {"user": "finance@example.test"}),
            patch("egid_core.api.v1.finance_approvals.frappe.get_roles", return_value=["EGID Finance Officer"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                finance_approvals.owner_approve_consultation_payment("REQ-1")

    def test_finance_review_requires_finance_role(self):
        from egid_core.api.v1 import finance_approvals
        with (
            patch.dict(frappe.session, {"user": "owner@example.test"}),
            patch("egid_core.api.v1.finance_approvals.frappe.get_roles", return_value=["EGID Owner"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                finance_approvals.finance_review_consultation_payment("REQ-1", "Approved")

    def test_owner_cannot_approve_before_finance_review(self):
        from egid_core.api.v1 import finance_approvals
        doc = frappe._dict(name="REQ-1", finance_review_status="Pending Review")
        with (
            patch.dict(frappe.session, {"user": "owner@example.test"}),
            patch("egid_core.api.v1.finance_approvals.frappe.get_roles", return_value=["EGID Owner"]),
            patch("egid_core.api.v1.finance_approvals._locked_request", return_value=doc),
        ):
            with self.assertRaises(frappe.ValidationError):
                finance_approvals.owner_approve_consultation_payment("REQ-1")

    def test_system_manager_cannot_act_as_owner_approver_even_with_owner_role(self):
        from egid_core.api.v1 import finance_approvals
        with (
            patch.dict(frappe.session, {"user": "owner-system-manager@example.test"}),
            patch("egid_core.api.v1.finance_approvals.frappe.get_roles", return_value=["System Manager", "EGID Owner"]),
            patch("egid_core.api.v1.finance_approvals.frappe.log_error"),
            patch("egid_core.api.v1.finance_approvals.frappe.throw", side_effect=frappe.PermissionError),
            patch("egid_core.api.v1.finance_approvals._locked_request") as locked_request,
        ):
            with self.assertRaises(frappe.PermissionError):
                finance_approvals.owner_approve_consultation_payment("REQ-2")
        locked_request.assert_not_called()

    def test_owner_without_conflicting_roles_can_approve_after_independent_finance_review(self):
        from egid_core.api.v1 import finance_approvals
        comments = []
        saved = {"count": 0}
        doc = frappe._dict(
            name="REQ-2",
            finance_review_status="Approved",
            finance_reviewed_by="finance@example.test",
            save=lambda ignore_permissions=False: saved.update(count=saved["count"] + 1, ignore_permissions=ignore_permissions),
            add_comment=lambda comment_type, text: comments.append((comment_type, text)),
        )
        with (
            patch.dict(frappe.session, {"user": "owner@example.test"}),
            patch("egid_core.api.v1.finance_approvals.frappe.get_roles", return_value=["EGID Owner"]),
            patch("egid_core.api.v1.finance_approvals._locked_request", return_value=doc),
        ):
            result = finance_approvals.owner_approve_consultation_payment("REQ-2")
        self.assertEqual(result["owner_approval_status"], "Approved")
        self.assertEqual(doc.owner_approved_by, "owner@example.test")
        self.assertEqual(saved["count"], 1)
        self.assertEqual(len(comments), 1)

    def test_finance_reviewer_cannot_also_be_owner(self):
        from egid_core.api.v1 import finance_approvals
        with (
            patch.dict(frappe.session, {"user": "dual@example.test"}),
            patch("egid_core.api.v1.finance_approvals.frappe.get_roles", return_value=["EGID Finance Officer", "EGID Owner"]),
        ):
            with self.assertRaises(frappe.PermissionError):
                finance_approvals.finance_review_consultation_payment("REQ-3", "Approved")

    def test_owner_cannot_approve_own_finance_review(self):
        from egid_core.api.v1 import finance_approvals
        doc = frappe._dict(name="REQ-4", finance_review_status="Approved", finance_reviewed_by="owner@example.test")
        with (
            patch.dict(frappe.session, {"user": "owner@example.test"}),
            patch("egid_core.api.v1.finance_approvals.frappe.get_roles", return_value=["EGID Owner"]),
            patch("egid_core.api.v1.finance_approvals._locked_request", return_value=doc),
        ):
            with self.assertRaises(frappe.ValidationError):
                finance_approvals.owner_approve_consultation_payment("REQ-4")
    def test_finance_decision_invalidates_previous_owner_approval(self):
        from egid_core.api.v1 import finance_approvals
        comments = []
        saved = {"count": 0}
        doc = frappe._dict(
            name="REQ-1",
            consultation_payment_status="Paid",
            save=lambda ignore_permissions=False: saved.update(count=saved["count"] + 1, ignore_permissions=ignore_permissions),
            add_comment=lambda comment_type, text: comments.append((comment_type, text)),
        )
        with (
            patch.dict(frappe.session, {"user": "finance@example.test"}),
            patch("egid_core.api.v1.finance_approvals.frappe.get_roles", return_value=["EGID Finance Officer"]),
            patch("egid_core.api.v1.finance_approvals._locked_request", return_value=doc),
            patch("egid_core.api.v1.finance_approvals.now_datetime", return_value="2026-12-14 00:00:00"),
        ):
            result = finance_approvals.finance_review_consultation_payment("REQ-1", "Approved")
        self.assertEqual(result["finance_review_status"], "Approved")
        self.assertEqual(doc.consultation_payment_status, "Paid")
        self.assertEqual(doc.owner_approval_status, "Awaiting Finance Review")
        self.assertEqual(saved["count"], 1)
        self.assertEqual(len(comments), 1)

    def test_complete_consultation_finance_owner_and_customer_disclosure_cycle(self):
        """Exercise a real request through independent finance/owner approvals and portal disclosure."""
        from egid_core.api.v1 import finance_approvals, projects

        def make_user(email, first_name, user_type, role):
            if frappe.db.exists("User", email):
                frappe.delete_doc("User", email, force=1, ignore_permissions=True)
            user = frappe.get_doc({
                "doctype": "User",
                "email": email,
                "first_name": first_name,
                "enabled": 1,
                "user_type": user_type,
                "send_welcome_email": 0,
            })
            user.insert(ignore_permissions=True)
            user.add_roles(role)
            return email

        client = make_user(
            "egid.cycle.client@example.test", "EGID Cycle Client", "Website User", "EGID Client"
        )
        finance = make_user(
            "egid.cycle.finance@example.test", "EGID Cycle Finance", "System User", "EGID Finance Officer"
        )
        owner = make_user(
            "egid.cycle.owner@example.test", "EGID Cycle Owner", "System User", "EGID Owner"
        )

        # Client submits a genuine consultation request through the DocType controller.
        frappe.set_user(client)
        from egid_core.privacy import build_contact_data_consent_snapshot
        request = frappe.get_doc({
            "doctype": "EGID Service Request",
            **build_contact_data_consent_snapshot(),
            "request_type": "Consultation",
            "subject": "EGID end-to-end consultation cycle test",
            "contact_name": "EGID Cycle Client",
            "contact_email": client,
            "preferred_channel": "Email",
            "contact_data_consent": 1,
        })
        request.insert(ignore_permissions=True)
        frappe.db.set_value("EGID Service Request", request.name, {
            "consultation_fee_amount": 1000,
            "consultation_fee_currency": "EGP",
            "consultation_amount_paid": 400,
            "consultation_remaining_balance": 600,
            "consultation_payment_status": "Under Review",
            "consultation_due_date": "2026-12-31",
        })

        # Before approval, the customer portal must not disclose any financial summary.
        before = projects.get_my_egid_portal_overview()
        self.assertEqual(before["total_requests"], 1)
        self.assertIsNone(before["requests"][0]["financial_summary"])

        # Finance reviews independently; owner approval is still pending.
        frappe.set_user(finance)
        finance_result = finance_approvals.finance_review_consultation_payment(
            request.name, "Approved", "Verified against external settlement evidence"
        )
        self.assertEqual(finance_result["finance_review_status"], "Approved")
        self.assertEqual(finance_result["owner_approval_status"], "Awaiting Finance Review")

        frappe.set_user(client)
        after_finance_only = projects.get_my_egid_portal_overview()
        self.assertIsNone(after_finance_only["requests"][0]["financial_summary"])

        # Owner performs the second, independent approval.
        frappe.set_user(owner)
        owner_result = finance_approvals.owner_approve_consultation_payment(
            request.name, "Approved", "Owner approval for customer disclosure"
        )
        self.assertEqual(owner_result["owner_approval_status"], "Approved")

        # Even a System Manager account cannot bypass the server-side approval workflow.
        request.reload()
        request.owner_approval_status = "Rejected"
        with self.assertRaises(frappe.PermissionError):
            request.save(ignore_permissions=True)

        # The same customer now sees only the approved financial projection.
        frappe.set_user(client)
        after_both_approvals = projects.get_my_egid_portal_overview()
        summary = after_both_approvals["requests"][0]["financial_summary"]
        self.assertEqual(summary["fee_amount"], 1000)
        self.assertEqual(summary["currency"], "EGP")
        self.assertEqual(summary["amount_paid"], 400)
        self.assertEqual(summary["remaining_balance"], 600)
        self.assertEqual(summary["payment_state"], "Under Review")
        self.assertEqual(after_both_approvals["scope"], "owner_only")
