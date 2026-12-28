"""MariaDB-backed Stage 7 consultation settlement integration tests.

These tests use real Frappe documents and dedicated non-Administrator actors.
They complement the focused mock-based regression tests; they do not replace them.
"""
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestStage7PaymentIntegration(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")

    def _protected_snapshot(self, service_request):
        fields = ["consultation_fee_amount", "consultation_amount_paid", "consultation_remaining_balance", "consultation_payment_status", "finance_review_status", "finance_reviewed_by", "finance_reviewed_on", "owner_approval_status", "owner_approved_by", "owner_approved_on", "consultation_appointment_status", "consultation_event"]
        values = frappe.db.get_value("EGID Service Request", service_request, fields, as_dict=True)
        return {"values": dict(values), "receipts": frappe.db.count("EGID Consultation Payment Receipt", {"service_request": service_request}), "events": frappe.db.count("Event", {"reference_doctype": "EGID Service Request", "reference_docname": service_request})}

    def _assert_denied_without_changes(self, service_request, action):
        before = self._protected_snapshot(service_request)
        with self.assertRaises(frappe.PermissionError):
            action()
        self.assertEqual(self._protected_snapshot(service_request), before)

    def _make_user(self, suffix, role, extra_roles=(), user_type="System User"):
        email = f"egid-stage7-{suffix}@example.test"
        if not frappe.db.exists("User", email):
            user = frappe.get_doc({
                "doctype": "User",
                "email": email,
                "first_name": f"EGID Stage 7 {suffix}",
                "enabled": 1,
                "user_type": user_type,
                "send_welcome_email": 0,
                "roles": [{"role": item} for item in (role, *extra_roles)],
            })
            user.insert(ignore_permissions=True)
        frappe.clear_cache(user=email)
        actual = set(frappe.get_roles(email))
        self.assertIn(role, actual)
        return email

    def _actors(self, suffix):
        return {
            "client": self._make_user(suffix + "-client", "EGID Client", user_type="Website User"),
            "finance": self._make_user(suffix + "-finance", "EGID Finance Officer"),
            "reviewer": self._make_user(suffix + "-reviewer", "EGID Finance Officer"),
            "owner": self._make_user(suffix + "-owner", "EGID Owner"),
            "project": self._make_user(suffix + "-project", "EGID Project Manager"),
            "conflicted": self._make_user(
                suffix + "-conflicted", "EGID Finance Officer", ("EGID Owner",)
            ),
        }

    def _create_consultation(self, client, suffix):
        from egid_core.api.v1 import requests

        frappe.set_user(client)
        result = requests.create_service_request(
            request_type="Consultation",
            subject=f"Stage 7 integration {suffix}",
            contact_name="Integration Test Client",
            contact_email=client,
            preferred_channel="Email",
            preferred_contact_window="Flexible",
            request_details="MariaDB-backed Stage 7 lifecycle integration test.",
            contact_data_consent=1,
        )
        doc = frappe.get_doc("EGID Service Request", result["name"])
        self.assertEqual(doc.requested_by, client)
        self.assertEqual(doc.request_type, "Consultation")
        self.assertTrue(doc.contact_data_consent)
        return doc.name

    def test_persisted_consultation_settlement_sod_audit_and_appointment(self):
        from egid_core.api.v1 import finance_approvals, requests

        original_user = frappe.session.user
        suffix = frappe.generate_hash(length=8)
        actors = self._actors(suffix)
        service_request = self._create_consultation(actors["client"], suffix)
        slot = frappe.utils.add_to_date(frappe.utils.now_datetime(), days=14)

        try:
            # Customer requests a future slot; this is not yet a confirmed event.
            frappe.set_user(actors["client"])
            slot_result = requests.request_consultation_slot(service_request, str(slot))
            self.assertEqual(slot_result["appointment_status"], "Requested")
            self.assertFalse(frappe.db.get_value(
                "EGID Service Request", service_request, "consultation_event"
            ))

            # A finance-only actor sets the fee and records an append-only settlement.
            frappe.set_user(actors["finance"])
            requests.set_consultation_fee(service_request, 1000, currency="EGP")
            payment = requests.record_consultation_payment(
                name=service_request,
                amount=1000,
                confirmation_type="Manual Confirmation",
                currency="EGP",
                settlement_reference=f"STG7-{suffix}",
                confirmation_note="Verified manually against the approved bank statement.",
            )
            persisted = frappe.get_doc("EGID Service Request", service_request)
            self.assertEqual(float(persisted.consultation_amount_paid), 1000)
            self.assertEqual(float(persisted.consultation_remaining_balance), 0)
            self.assertEqual(persisted.consultation_payment_status, "Paid")
            receipt = frappe.get_doc("EGID Consultation Payment Receipt", payment["receipt"])
            self.assertEqual(receipt.recorded_by, actors["finance"])
            self.assertEqual(receipt.service_request, service_request)

            # Duplicate reference and overpayment attempts must fail without new receipts.
            receipt_count = frappe.db.count(
                "EGID Consultation Payment Receipt", {"service_request": service_request}
            )
            with self.assertRaises(frappe.ValidationError):
                requests.record_consultation_payment(
                    service_request, 1000, "Manual Confirmation", currency="EGP",
                    settlement_reference=f"STG7-{suffix}",
                    confirmation_note="Duplicate reference must be rejected.",
                )
            with self.assertRaises(frappe.ValidationError):
                requests.record_consultation_payment(
                    service_request, 1, "Manual Confirmation", currency="EGP",
                    settlement_reference=f"STG7-OVER-{suffix}",
                    confirmation_note="Overpayment must be rejected.",
                )
            self.assertEqual(
                frappe.db.count("EGID Consultation Payment Receipt", {"service_request": service_request}),
                receipt_count,
            )

            # Finance review and owner approval are separated duties. The Project
            # Manager may confirm appointments, but cannot perform either approval.
            for actor_key in ("client", "project", "conflicted"):
                frappe.set_user(actors[actor_key])
                self._assert_denied_without_changes(service_request, lambda: finance_approvals.finance_review_consultation_payment(service_request, "Approved", "Unauthorized finance review."))
                self._assert_denied_without_changes(service_request, lambda: finance_approvals.owner_approve_consultation_payment(service_request, "Approved", "Unauthorized owner approval."))

            # Whoever recorded the money does not review it.
            frappe.set_user(actors["finance"])
            self._assert_denied_without_changes(service_request, lambda: finance_approvals.finance_review_consultation_payment(service_request, "Approved", "My own record."))

            # Appointment confirmation is a separate Project Manager duty.
            # Every other actor, including the dual-role/conflicted account, must
            # be denied before workflow-state validation and leave protected state intact.
            for actor_key in ("client", "finance", "owner", "conflicted"):
                frappe.set_user(actors[actor_key])
                self._assert_denied_without_changes(
                    service_request,
                    lambda: requests.confirm_consultation_appointment(service_request),
                )

            # The Project Manager is authorized to confirm appointments, but the
            # workflow must reject confirmation until Finance and Owner approvals.
            frappe.set_user(actors["project"])
            before_premature_project_confirmation = self._protected_snapshot(service_request)
            with self.assertRaises(frappe.ValidationError):
                requests.confirm_consultation_appointment(service_request)
            self.assertEqual(
                self._protected_snapshot(service_request),
                before_premature_project_confirmation,
            )

            # A legitimate Owner is blocked by workflow order before Finance review;
            # this is a ValidationError, not an authorization denial.
            frappe.set_user(actors["owner"])
            self._assert_denied_without_changes(
                service_request,
                lambda: finance_approvals.finance_review_consultation_payment(
                    service_request, "Approved", "Owner cannot perform finance review."
                ),
            )
            before_premature_owner_approval = self._protected_snapshot(service_request)
            with self.assertRaises(frappe.ValidationError):
                finance_approvals.owner_approve_consultation_payment(
                    service_request, "Approved", "Premature approval must fail."
                )
            self.assertEqual(self._protected_snapshot(service_request), before_premature_owner_approval)
            self._assert_denied_without_changes(
                service_request,
                lambda: requests.confirm_consultation_appointment(service_request),
            )

            # Finance review persists actor, timestamp and an audit Comment.
            frappe.set_user(actors["reviewer"])
            finance_approvals.finance_review_consultation_payment(
                service_request, "Approved", "Settlement matched to bank evidence."
            )
            persisted = frappe.get_doc("EGID Service Request", service_request)
            self.assertEqual(persisted.finance_review_status, "Approved")
            self.assertEqual(persisted.finance_reviewed_by, actors["reviewer"])
            self.assertTrue(persisted.finance_reviewed_on)
            finance_audit = frappe.get_all("Comment", filters={"reference_doctype": "EGID Service Request", "reference_name": service_request, "comment_type": "Edit", "content": ["like", "%EGID finance review Approved by " + actors["reviewer"] + "%"]}, fields=["name", "content", "owner"])
            self.assertTrue(finance_audit)
            self.assertEqual(finance_audit[-1].owner, actors["reviewer"])
            self.assertIn("Settlement matched to bank evidence.", finance_audit[-1].content)

            # Finance cannot act as the owner; the separate owner identity can approve.
            with self.assertRaises(frappe.PermissionError):
                finance_approvals.owner_approve_consultation_payment(
                    service_request, "Approved", "Finance must not approve as owner."
                )
            frappe.set_user(actors["owner"])
            finance_approvals.owner_approve_consultation_payment(
                service_request, "Approved", "Independent owner approval."
            )
            persisted = frappe.get_doc("EGID Service Request", service_request)
            self.assertEqual(persisted.owner_approval_status, "Approved")
            self.assertEqual(persisted.owner_approved_by, actors["owner"])
            self.assertTrue(persisted.owner_approved_on)
            owner_audit = frappe.get_all("Comment", filters={"reference_doctype": "EGID Service Request", "reference_name": service_request, "comment_type": "Edit", "content": ["like", "%EGID owner financial disclosure Approved by " + actors["owner"] + "%"]}, fields=["name", "content", "owner"])
            self.assertTrue(owner_audit)
            self.assertEqual(owner_audit[-1].owner, actors["owner"])
            self.assertIn("Independent owner approval.", owner_audit[-1].content)

            # Appointment confirmation is restricted to a distinct Project Manager.
            frappe.set_user(actors["owner"])
            with self.assertRaises(frappe.PermissionError):
                requests.confirm_consultation_appointment(service_request)
            frappe.set_user(actors["project"])
            confirmed = requests.confirm_consultation_appointment(service_request)
            persisted = frappe.get_doc("EGID Service Request", service_request)
            event = frappe.get_doc("Event", confirmed["event"])
            self.assertEqual(persisted.consultation_appointment_status, "Confirmed")
            self.assertEqual(persisted.consultation_event, event.name)
            self.assertEqual(event.reference_doctype, "EGID Service Request")
            self.assertEqual(event.reference_docname, service_request)
            self.assertEqual(event.event_type, "Private")

            # A receipt is immutable and cannot be deleted by its finance creator.
            frappe.set_user(actors["finance"])
            receipt.reload()
            with self.assertRaises(frappe.ValidationError):
                receipt.amount = 999
                receipt.save()
            with self.assertRaises(frappe.PermissionError):
                frappe.delete_doc("EGID Consultation Payment Receipt", receipt.name)
            self.assertEqual(
                float(frappe.db.get_value("EGID Consultation Payment Receipt", receipt.name, "amount")),
                1000,
            )
        finally:
            frappe.set_user(original_user)

    def test_failed_parent_save_rolls_back_receipt_insert_and_financial_totals(self):
        from egid_core.api.v1 import requests
        from egid_core.egid_services.doctype.egid_service_request.egid_service_request import (
            EGIDServiceRequest,
        )

        original_user = frappe.session.user
        suffix = frappe.generate_hash(length=8)
        actors = self._actors("rollback-" + suffix)
        service_request = self._create_consultation(actors["client"], suffix)
        try:
            frappe.set_user(actors["finance"])
            requests.set_consultation_fee(service_request, 500, currency="EGP")
            savepoint = "stage7_receipt_atomicity"
            frappe.db.savepoint(savepoint)
            with patch.object(EGIDServiceRequest, "save", side_effect=RuntimeError("forced parent save failure")):
                with self.assertRaises(RuntimeError):
                    requests.record_consultation_payment(
                        service_request, 500, "Manual Confirmation", currency="EGP",
                        settlement_reference=f"STG7-ROLLBACK-{suffix}",
                        confirmation_note="Atomicity rollback probe.",
                    )
            frappe.db.rollback(save_point=savepoint)
            self.assertEqual(
                frappe.db.count("EGID Consultation Payment Receipt", {"service_request": service_request}),
                0,
            )
            persisted = frappe.get_doc("EGID Service Request", service_request)
            self.assertEqual(float(persisted.consultation_amount_paid or 0), 0)
            self.assertEqual(persisted.consultation_payment_status, "Unpaid")
        finally:
            frappe.set_user(original_user)
