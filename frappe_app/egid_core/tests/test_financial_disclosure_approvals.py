"""Tests for EGID's finance-review then owner-approval disclosure gate."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from egid_core.api.v1 import projects, requests


class TestFinancialDisclosureApprovals(unittest.TestCase):
    def setUp(self):
        # Settings, texts and record types are read once here, so that a mock below never meets a cold cache.
        requests.frappe.utils.now_datetime()
        requests.frappe._("Not permitted")
        requests.frappe.get_meta("Error Log")
        # Administrator is always denied, so the actor must not depend on earlier tests.
        actor = patch.dict(requests.frappe.session, {"user": "disclosure-actor@example.test"})
        actor.start()
        self.addCleanup(actor.stop)
        # Who entered the amount is checked against the database in review_attack_acceptance.
        entered = patch.object(requests, "refuse_own_money_review")
        entered.start()
        self.addCleanup(entered.stop)
        self.doc = SimpleNamespace(
            name="SR-TEST-0001",
            finance_review_status="Pending Review",
            owner_approval_status="Awaiting Finance Review",
            finance_reviewed_by="finance-reviewer@example.test",
            finance_reviewed_on=None,
            finance_review_note=None,
            owner_approval_note=None,
            owner_approved_by=None,
            owner_approved_on=None,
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
        self.assertEqual(self.doc.finance_reviewed_by, requests.frappe.session.user)
        self.assertEqual(self.doc.finance_review_note, "Evidence checked")
        self.assertIsNotNone(self.doc.finance_reviewed_on)
        self.doc.save.assert_called_once_with(ignore_permissions=True)
        self.doc.add_comment.assert_called_once()

    @patch.object(requests.frappe.db, "sql")
    @patch.object(requests.frappe, "get_doc")
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Owner"])
    def test_owner_can_approve_only_after_finance_review(self, _roles, get_doc, _sql):
        self.doc.finance_review_status = "Approved"
        self.doc.finance_reviewed_by = "finance-reviewer@example.test"
        get_doc.return_value = self.doc

        result = requests.approve_service_request_financial_disclosure(
            "SR-TEST-0001", "Approved", "Owner reviewed"
        )

        self.assertEqual(result["owner_approval_status"], "Approved")
        self.assertEqual(self.doc.owner_approval_note, "Owner reviewed")
        self.assertEqual(self.doc.owner_approved_by, requests.frappe.session.user)
        self.assertIsNotNone(self.doc.owner_approved_on)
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
        self.doc.owner_approval_note = "Old owner approval"
        get_doc.return_value = self.doc

        requests.review_service_request_financials(
            "SR-TEST-0001", "Rejected", "Evidence needs correction"
        )

        self.assertEqual(self.doc.finance_review_status, "Rejected")
        self.assertEqual(self.doc.owner_approval_status, "Awaiting Finance Review")
        self.assertIsNone(self.doc.owner_approval_note)
        self.assertIsNone(self.doc.owner_approved_by)
        self.assertIsNone(self.doc.owner_approved_on)
        self.assertEqual(self.doc.finance_review_note, "Evidence needs correction")
        self.assertEqual(self.doc.finance_reviewed_by, requests.frappe.session.user)
        self.doc.save.assert_called_once_with(ignore_permissions=True)

    @patch.object(requests.frappe.db, "sql")
    @patch.object(requests.frappe, "get_doc")
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Finance Officer"])
    def test_repeated_finance_review_requires_fresh_owner_approval(
        self, _roles, get_doc, _sql
    ):
        self.doc.finance_review_status = "Approved"
        self.doc.owner_approval_status = "Approved"
        self.doc.owner_approval_note = "Previous approval"
        get_doc.return_value = self.doc

        requests.review_service_request_financials(
            "SR-TEST-0001", "Approved", "Rechecked evidence"
        )

        self.assertEqual(self.doc.owner_approval_status, "Awaiting Finance Review")
        self.assertIsNone(self.doc.owner_approval_note)
        self.assertIsNone(self.doc.owner_approved_by)
        self.assertIsNone(self.doc.owner_approved_on)
        self.assertEqual(self.doc.finance_review_note, "Rechecked evidence")

    @patch.object(requests.frappe, "throw", side_effect=PermissionError("denied"))
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Finance Officer"])
    def test_finance_officer_cannot_replace_owner_approval(self, _roles, _throw):
        with self.assertRaises(PermissionError):
            requests.approve_service_request_financial_disclosure(
                "SR-TEST-0001", "Approved"
            )

    @patch.object(requests.frappe, "throw", side_effect=PermissionError("separation of duties"))
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Finance Officer", "EGID Owner"])
    def test_owner_cannot_perform_finance_review(self, _roles, _throw):
        with self.assertRaises(PermissionError):
            requests.review_service_request_financials(
                "SR-TEST-0001", "Approved", "Not allowed"
            )

    @patch.object(requests.frappe.db, "sql")
    @patch.object(requests.frappe, "get_doc")
    @patch.object(requests.frappe, "throw", side_effect=PermissionError("independent reviewer required"))
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Owner"])
    def test_owner_cannot_approve_own_finance_review(
        self, _roles, _throw, get_doc, _sql
    ):
        self.doc.finance_review_status = "Approved"
        self.doc.finance_reviewed_by = "owner@example.test"
        get_doc.return_value = self.doc
        with patch.dict(requests.frappe.session, {"user": "owner@example.test"}, clear=False):
            with self.assertRaises(PermissionError):
                requests.approve_service_request_financial_disclosure(
                    "SR-TEST-0001", "Approved", "Self approval"
                )

    @patch.object(requests.frappe.db, "sql")
    @patch.object(requests.frappe, "get_doc")
    @patch.object(requests.frappe, "throw", side_effect=ValueError("finance gate required"))
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Owner"])
    def test_owner_cannot_approve_before_finance_review(
        self, _roles, _throw, get_doc, _sql
    ):
        self.doc.finance_review_status = "Pending Review"
        get_doc.return_value = self.doc

        with self.assertRaises(ValueError):
            requests.approve_service_request_financial_disclosure(
                "SR-TEST-0001", "Approved"
            )
        self.doc.save.assert_not_called()


    @patch("egid_core.api.v1.shared_access.shared_with", new=lambda user: {})
    @patch.object(projects.frappe, "get_roles", return_value=["EGID Client"])
    @patch.object(projects.frappe, "get_all")
    def test_portal_scopes_requests_and_projects_to_authenticated_client(
        self, get_all, _roles
    ):
        class AttrDict(dict):
            __getattr__ = dict.__getitem__

        get_all.side_effect = [
            [AttrDict(name="SR-OWN", request_type="Consultation", status="Under Review")],
            [],
            [],
            [],
            [],
            [],
            [],
        ]
        with patch.dict(projects.frappe.session, {"user": "client-a@example.test"}, clear=False):
            result = projects.get_my_egid_portal_overview()

        self.assertEqual(result["scope"], "owner_only")
        self.assertEqual(result["requests"][0]["name"], "SR-OWN")
        self.assertIsNone(result["requests"][0]["financial_summary"])
        self.assertEqual(get_all.call_args_list[0].kwargs["filters"],
                         {"requested_by": "client-a@example.test"})
        self.assertEqual(get_all.call_args_list[1].kwargs["filters"],
                         {"client_user": "client-a@example.test"})

    @patch("egid_core.api.v1.shared_access.shared_with", new=lambda user: {})
    @patch.object(projects.frappe, "get_roles", return_value=["EGID Client"])
    @patch.object(projects.frappe, "get_all")
    def test_portal_discloses_financial_summary_only_after_both_approvals(
        self, get_all, _roles
    ):
        class AttrDict(dict):
            __getattr__ = dict.__getitem__

        get_all.side_effect = [
            [AttrDict(name="SR-OWN", request_type="Consultation", status="Under Review")],
            [],
            [],
            [AttrDict(
                name="SR-OWN",
                consultation_fee_amount=1500,
                consultation_fee_currency="EGP",
                consultation_amount_paid=500,
                consultation_remaining_balance=1000,
                consultation_payment_status="Partially Paid",
                consultation_due_date="2026-12-20",
            )],
            [],
            [],
            [],
        ]
        with patch.dict(projects.frappe.session, {"user": "client-a@example.test"}, clear=False):
            result = projects.get_my_egid_portal_overview()

        self.assertEqual(result["requests"][0]["financial_summary"]["fee_amount"], 1500)
        self.assertEqual(result["requests"][0]["financial_summary"]["amount_paid"], 500)
        finance_filters = get_all.call_args_list[3].kwargs["filters"]
        self.assertEqual(finance_filters["finance_review_status"], "Approved")
        self.assertEqual(finance_filters["owner_approval_status"], "Approved")

    @patch.object(requests.frappe, "throw", side_effect=PermissionError("owner cannot perform finance operations"))
    @patch.object(requests.frappe, "get_roles", return_value=["System Manager", "EGID Owner"])
    def test_owner_with_system_manager_role_cannot_perform_finance_operations(
        self, _roles, _throw
    ):
        for action in (
            lambda: requests.set_consultation_fee("SR-TEST-0001", 1500),
            lambda: requests.confirm_service_cost("SR-TEST-0001", 1500, "/private/cost.pdf"),
            lambda: requests.record_consultation_payment(
                "SR-TEST-0001", 100, "Manual Confirmation", confirmation_note="Receipt checked"
            ),
            lambda: requests.review_service_request_financials(
                "SR-TEST-0001", "Approved", "Finance review"
            ),
        ):
            with self.assertRaises(PermissionError):
                action()

    @patch.object(requests.frappe, "throw", side_effect=PermissionError("denied"))
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Project Manager"])
    def test_project_manager_cannot_set_or_read_financial_fee_actions(
        self, _roles, _throw
    ):
        with self.assertRaises(PermissionError):
            requests.set_consultation_fee("SR-TEST-0001", 1500)
        with self.assertRaises(PermissionError):
            requests.confirm_service_cost("SR-TEST-0001", 1500, "/private/cost.pdf")


    @patch.object(requests.frappe, "throw", side_effect=PermissionError("finance role required"))
    @patch.object(requests.frappe, "get_roles", return_value=["System Manager"])
    def test_system_manager_without_finance_role_cannot_perform_financial_operations(
        self, _roles, _throw
    ):
        for action in (
            lambda: requests.set_consultation_fee("SR-TEST-0001", 1500),
            lambda: requests.confirm_service_cost("SR-TEST-0001", 1500, "/private/cost.pdf"),
            lambda: requests.record_consultation_payment(
                "SR-TEST-0001", 100, "Manual Confirmation", confirmation_note="Receipt checked"
            ),
        ):
            with self.assertRaises(PermissionError):
                action()



    @patch.object(requests.frappe, "throw", side_effect=PermissionError("owner cannot act as finance"))
    @patch.object(requests.frappe, "get_roles", return_value=["EGID Owner", "EGID Finance Officer"])
    def test_owner_with_finance_role_cannot_perform_financial_operations(
        self, _roles, _throw
    ):
        with self.assertRaises(PermissionError):
            requests.set_consultation_fee("SR-TEST-0001", 1500)


if __name__ == "__main__":
    unittest.main()
