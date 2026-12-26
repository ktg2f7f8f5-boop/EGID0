"""Post-fix verification draft for Stage 7 P1 fix (separate draft; not applied).

Verifies full sequential contract after keeping consultation_payment_status
strictly for settlement state (Unpaid / Partially Paid / Paid) and routing
finance_approvals.py through doc.save() + egid_finance_approval_action + add_comment().
"""

from datetime import datetime
import unittest
from unittest.mock import patch

import frappe
from frappe.utils import flt

from egid_core.api.v1 import finance_approvals, requests
from egid_core.egid_services.doctype.egid_consultation_payment_receipt.egid_consultation_payment_receipt import (
    EGIDConsultationPaymentReceipt,
)


class _InMemoryServiceRequest(frappe._dict):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.save_calls = []
        self.db_set_calls = []
        self.add_comment_calls = []

    def db_set(self, fieldname, value=None, update_modified=True):
        if isinstance(fieldname, dict):
            self.update(fieldname)
            self.db_set_calls.append(dict(fieldname))
        else:
            self[fieldname] = value
            self.db_set_calls.append({fieldname: value})

    def save(self, ignore_permissions=False):
        self.save_calls.append({
            "ignore_permissions": ignore_permissions,
            "payment_flag": frappe.flags.get("egid_consultation_payment_action"),
            "finance_flag": frappe.flags.get("egid_finance_approval_action"),
        })

    def add_comment(self, comment_type, text):
        self.add_comment_calls.append({"comment_type": comment_type, "text": text})


def _make_request():
    return _InMemoryServiceRequest(
        name="SR-POSTFIX-0001",
        subject="Stage 7 Post-Fix Consultation",
        request_type="Consultation",
        consultation_fee_amount=1000,
        consultation_amount_paid=0,
        consultation_remaining_balance=1000,
        consultation_payment_status="Unpaid",
        consultation_payment_reviewed_by=None,
        consultation_payment_reviewed_on=None,
        consultation_payment_review_note=None,
        finance_review_status="Pending Review",
        finance_reviewed_by=None,
        finance_reviewed_on=None,
        finance_review_note=None,
        owner_approval_status="Awaiting Finance Review",
        owner_approved_by=None,
        owner_approved_on=None,
        owner_approval_note=None,
        requested_consultation_datetime="2098-04-15 10:00:00",
        consultation_event=None,
    )


def _apply_full_receipt(parent, receipt_amount=1000):
    receipt = frappe._dict(
        service_request=parent.name,
        amount=receipt_amount,
        recorded_by="finance@example.test",
        recorded_on="2026-12-18 02:00:00",
    )
    receipt_mod = (
        "egid_core.egid_services.doctype.egid_consultation_payment_receipt"
        ".egid_consultation_payment_receipt"
    )
    with (
        patch(f"{receipt_mod}.frappe.get_doc", return_value=parent),
        patch(f"{receipt_mod}.frappe.get_all", return_value=[frappe._dict(amount=receipt_amount)]),
    ):
        EGIDConsultationPaymentReceipt.after_insert(receipt)
    return receipt


class TestStage7PaymentStatusPostFix(unittest.TestCase):
    def test_approved_finance_review_preserves_paid_and_confirms_appointment(self):
        parent = _make_request()
        receipt = _apply_full_receipt(parent, receipt_amount=1000)

        with (
            patch.object(finance_approvals, "_require_role", return_value="finance@example.test"),
            patch.object(finance_approvals.frappe, "get_roles", return_value=["EGID Finance Officer"]),
            patch.object(finance_approvals, "_locked_request", return_value=parent),
            patch.object(finance_approvals, "now_datetime", return_value="2026-12-18 02:05:00"),
        ):
            fin_res = finance_approvals.finance_review_consultation_payment(
                parent.name, "Approved", "Receipt verified"
            )

        self.assertEqual(fin_res["finance_review_status"], "Approved")
        self.assertEqual(parent.consultation_payment_status, "Paid")
        self.assertEqual(parent.finance_reviewed_by, "finance@example.test")
        self.assertEqual(parent.consultation_payment_reviewed_by, "finance@example.test")
        self.assertEqual(len(parent.db_set_calls), 0)
        self.assertEqual(len(parent.add_comment_calls), 1)
        self.assertIs(parent.save_calls[-1]["finance_flag"], True)
        self.assertFalse(getattr(frappe.flags, "egid_finance_approval_action", False))

        with (
            patch.object(finance_approvals, "_require_role", return_value="owner@example.test"),
            patch.object(finance_approvals, "_locked_request", return_value=parent),
            patch.object(finance_approvals, "now_datetime", return_value="2026-12-18 02:10:00"),
        ):
            owner_res = finance_approvals.owner_approve_consultation_payment(
                parent.name, "Approved", "Owner approved disclosure"
            )

        self.assertEqual(owner_res["owner_approval_status"], "Approved")
        self.assertEqual(parent.owner_approved_by, "owner@example.test")
        self.assertEqual(len(parent.db_set_calls), 0)
        self.assertEqual(len(parent.add_comment_calls), 2)
        self.assertEqual(receipt.amount, 1000)

        # Full confirmation check: all 5 conditions verified (Paid, Approved, reviewer, full amount, no conflict)
        self.assertEqual(parent.consultation_payment_status, "Paid")
        self.assertEqual(parent.finance_review_status, "Approved")
        self.assertTrue(parent.finance_reviewed_by)
        self.assertEqual(parent.consultation_fee_amount, 1000)
        self.assertEqual(parent.consultation_amount_paid, 1000)
        self.assertEqual(parent.consultation_remaining_balance, 0)

        created_event = frappe._dict(name="EVT-STAGE7-0001")
        created_event.insert = lambda ignore_permissions=False: None
        with (
            patch.object(requests, "_require_project_workflow_admin"),
            patch.object(requests, "_get_owned_consultation", return_value=parent),
            patch.object(requests.frappe.utils, "flt", side_effect=flt),
            patch.object(requests.frappe.utils, "get_datetime", side_effect=lambda v: datetime.strptime(v, "%Y-%m-%d %H:%M:%S")),
            patch.object(requests.frappe.utils, "now_datetime", return_value=datetime(2026, 12, 18, 2, 15, 0)),
            patch.object(requests, "_lock_consultation_days") as lock_days,
            patch.object(requests.frappe.db, "sql", return_value=[]),
            patch.object(requests.frappe, "get_doc", return_value=created_event),
        ):
            confirm_res = requests.confirm_consultation_appointment(parent.name)

        lock_days.assert_called_once()
        self.assertEqual(confirm_res["appointment_status"], "Confirmed")
        self.assertEqual(confirm_res["event"], "EVT-STAGE7-0001")
        self.assertEqual(parent.consultation_appointment_status, "Confirmed")
        self.assertEqual(parent.consultation_event, "EVT-STAGE7-0001")

    def test_rejected_finance_review_preserves_paid_resets_owner_and_blocks_confirm(self):
        parent = _make_request()
        _apply_full_receipt(parent, receipt_amount=1000)
        parent.owner_approval_status = "Approved"
        parent.owner_approved_by = "owner@example.test"
        parent.owner_approved_on = "2026-12-18 02:10:00"
        parent.owner_approval_note = "Prior owner approval"

        with (
            patch.object(finance_approvals, "_require_role", return_value="finance@example.test"),
            patch.object(finance_approvals.frappe, "get_roles", return_value=["EGID Finance Officer"]),
            patch.object(finance_approvals, "_locked_request", return_value=parent),
            patch.object(finance_approvals, "now_datetime", return_value="2026-12-18 02:15:00"),
        ):
            fin_res = finance_approvals.finance_review_consultation_payment(
                parent.name, "Rejected", "Transfer proof unreadable"
            )

        self.assertEqual(fin_res["finance_review_status"], "Rejected")
        self.assertEqual(parent.consultation_payment_status, "Paid")
        self.assertEqual(parent.owner_approval_status, "Awaiting Finance Review")
        self.assertIsNone(parent.owner_approved_by)
        self.assertIsNone(parent.owner_approved_on)
        self.assertIsNone(parent.owner_approval_note)
        self.assertEqual(len(parent.db_set_calls), 0)
        self.assertEqual(len(parent.add_comment_calls), 1)

        with (
            patch.object(requests, "_require_project_workflow_admin"),
            patch.object(requests, "_get_owned_consultation", return_value=parent),
            patch.object(requests.frappe.utils, "flt", side_effect=flt),
            patch.object(requests.frappe, "throw", side_effect=frappe.ValidationError),
            patch.object(requests, "_lock_consultation_days") as lock_days,
        ):
            with self.assertRaises(frappe.ValidationError):
                requests.confirm_consultation_appointment(parent.name)
        lock_days.assert_not_called()


class TestStage7ReceiptFlagRestoration(unittest.TestCase):
    """Receipt after_insert must restore both flags exactly, including absence."""

    _MISSING = object()
    _FLAGS = (
        "egid_consultation_payment_action",
        "egid_finance_approval_action",
    )

    def setUp(self):
        self._original = {
            name: (name in frappe.flags, frappe.flags.get(name))
            for name in self._FLAGS
        }

    def tearDown(self):
        for name, (present, value) in self._original.items():
            if present:
                frappe.flags[name] = value
            else:
                frappe.flags.pop(name, None)

    def test_receipt_restores_all_preexisting_flag_states(self):
        receipt_module = (
            "egid_core.egid_services.doctype.egid_consultation_payment_receipt"
            ".egid_consultation_payment_receipt"
        )
        states = (self._MISSING, False, True, None)
        for payment_state in states:
            for finance_state in states:
                with self.subTest(payment=repr(payment_state), finance=repr(finance_state)):
                    for name, value in zip(self._FLAGS, (payment_state, finance_state)):
                        if value is self._MISSING:
                            frappe.flags.pop(name, None)
                        else:
                            frappe.flags[name] = value

                    parent = _make_request()
                    receipt = frappe._dict(
                        service_request=parent.name,
                        amount=1000,
                        recorded_by="finance@example.test",
                        recorded_on="2026-12-18 02:00:00",
                    )
                    with (
                        patch(f"{receipt_module}.frappe.get_doc", return_value=parent),
                        patch(
                            f"{receipt_module}.frappe.get_all",
                            return_value=[frappe._dict(amount=1000)],
                        ),
                    ):
                        EGIDConsultationPaymentReceipt.after_insert(receipt)

                    self.assertEqual(parent.save_calls[-1]["payment_flag"], True)
                    self.assertEqual(parent.save_calls[-1]["finance_flag"], True)
                    for name, expected in zip(self._FLAGS, (payment_state, finance_state)):
                        if expected is self._MISSING:
                            self.assertNotIn(name, frappe.flags)
                        else:
                            self.assertIn(name, frappe.flags)
                            self.assertIs(frappe.flags[name], expected)
