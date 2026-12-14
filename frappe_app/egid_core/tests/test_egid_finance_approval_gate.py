from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase


class TestEGIDFinanceApprovalGate(FrappeTestCase):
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

    def test_owner_can_approve_after_independent_finance_review(self):
        from egid_core.api.v1 import finance_approvals
        saved = {}
        doc = frappe._dict(name="REQ-2", finance_review_status="Approved", finance_reviewed_by="finance@example.test",
                           db_set=lambda values, **kwargs: saved.update(values))
        with (
            patch.dict(frappe.session, {"user": "owner@example.test"}),
            patch("egid_core.api.v1.finance_approvals.frappe.get_roles", return_value=["System Manager", "EGID Owner"]),
            patch("egid_core.api.v1.finance_approvals._locked_request", return_value=doc),
        ):
            result = finance_approvals.owner_approve_consultation_payment("REQ-2")
        self.assertEqual(result["owner_approval_status"], "Approved")
        self.assertEqual(saved["owner_approved_by"], "owner@example.test")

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
        saved = {}
        doc = frappe._dict(name="REQ-1", db_set=lambda values, **kwargs: saved.update(values))
        with (
            patch.dict(frappe.session, {"user": "finance@example.test"}),
            patch("egid_core.api.v1.finance_approvals.frappe.get_roles", return_value=["EGID Finance Officer"]),
            patch("egid_core.api.v1.finance_approvals._locked_request", return_value=doc),
            patch("egid_core.api.v1.finance_approvals.now_datetime", return_value="2026-12-14 00:00:00"),
        ):
            result = finance_approvals.finance_review_consultation_payment("REQ-1", "Approved")
        self.assertEqual(result["finance_review_status"], "Approved")
        self.assertEqual(saved["owner_approval_status"], "Awaiting Finance Review")
