"""Tests for EGID's finance-review then owner-approval disclosure gate."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from egid_core.api.v1 import requests


class TestFinancialDisclosureApprovals(unittest.TestCase):
    def setUp(self):
        self.doc = SimpleNamespace(
            name="SR-TEST-0001",
            finance_review_status="Pending",
            owner_approval_status="Pending",
            save=Mock(),
            add_comment=Mock(),
        )

    @patch.object(requests.frappe.db, "sql")
    @patch.object(requests.frappe, "get_doc")
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Finance Officer"])
    def test_finance_officer_can_complete_first_review_gate(self, _roles, get_doc, _sql):
        get_doc.return_value = self.doc

        result = requests.review_service_request_financials(
            "SR-TEST-0001", "Approved", "Evidence checked"
        )

        self.assertEqual(result["finance_review_status"], "Approved")
        self.assertEqual(self.doc.finance_review_status, "Approved")
        self.doc.save.assert_called_once_with(ignore_permissions=True)
        self.doc.add_comment.assert_called_once()

    @patch.object(requests.frappe.db, "sql")
    @patch.object(requests.frappe, "get_doc")
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Owner"])
    def test_owner_can_approve_only_after_finance_review(self, _roles, get_doc, _sql):
        self.doc.finance_review_status = "Approved"
        get_doc.return_value = self.doc

        result = requests.approve_service_request_financial_disclosure(
            "SR-TEST-0001", "Approved", "Owner reviewed"
        )

        self.assertEqual(result["owner_approval_status"], "Approved")
        self.doc.save.assert_called_once_with(ignore_permissions=True)
        self.doc.add_comment.assert_called_once()

    @patch.object(requests.frappe.db, "sql")
    @patch.object(requests.frappe, "get_doc")
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Finance Officer"])
    def test_changed_finance_decision_resets_previous_owner_approval(
        self, _roles, get_doc, _sql
    ):
        self.doc.finance_review_status = "Approved"
        self.doc.owner_approval_status = "Approved"
        get_doc.return_value = self.doc

        requests.review_service_request_financials(
            "SR-TEST-0001", "Rejected", "Evidence needs correction"
        )

        self.assertEqual(self.doc.finance_review_status, "Rejected")
        self.assertEqual(self.doc.owner_approval_status, "Pending")
        self.doc.save.assert_called_once_with(ignore_permissions=True)

    @patch.object(requests.frappe, "throw", side_effect=PermissionError("denied"))
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Finance Officer"])
    def test_finance_officer_cannot_replace_owner_approval(self, _roles, _throw):
        with self.assertRaises(PermissionError):
            requests.approve_service_request_financial_disclosure(
                "SR-TEST-0001", "Approved"
            )

    @patch.object(requests.frappe.db, "sql")
    @patch.object(requests.frappe, "get_doc")
    @patch.object(requests.frappe, "throw", side_effect=ValueError("finance gate required"))
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Owner"])
    def test_owner_cannot_approve_before_finance_review(
        self, _roles, _throw, get_doc, _sql
    ):
        self.doc.finance_review_status = "Pending"
        get_doc.return_value = self.doc

        with self.assertRaises(ValueError):
            requests.approve_service_request_financial_disclosure(
                "SR-TEST-0001", "Approved"
            )
        self.doc.save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
