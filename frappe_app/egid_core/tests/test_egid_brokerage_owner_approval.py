from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1 import brokerage


class TestEGIDBrokerageOwnerApproval(FrappeTestCase):
    def test_owner_approval_api_is_post_only(self):
        self.assertEqual(
            set(frappe.allowed_http_methods_for_whitelisted_func.get(
                brokerage.review_commission_receipt_owner_approval
            ) or []),
            {"POST"},
        )
        self.assertEqual(
            set(frappe.allowed_http_methods_for_whitelisted_func.get(
                brokerage.reconcile_commission_receipt
            ) or []),
            {"POST"},
        )

    def test_finance_cannot_approve_receipt(self):
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Finance Officer"}):
            with patch.dict(frappe.session, {"user": "finance-owner-approval-test@example.test"}):
                with self.assertRaises(frappe.PermissionError):
                    brokerage.review_commission_receipt_owner_approval(
                        name="EGID-RCP-TEST", decision="Approved"
                    )

    def test_owner_cannot_approve_before_finance_reconciliation(self):
        receipt = SimpleNamespace(
            commission="EGID-COM-TEST",
            reconciliation_status="Pending Reconciliation",
            owner_approval_status="Pending Owner Approval",
        )
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Owner"}):
            with patch.dict(frappe.session, {"user": "egid-owner-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=receipt):
                    with patch("egid_core.api.v1.brokerage._lock_brokerage_commission"):
                        with patch("egid_core.api.v1.brokerage._lock_brokerage_receipt", return_value=SimpleNamespace(
                            commission="EGID-COM-TEST",
                            reconciliation_status="Pending Reconciliation",
                            owner_approval_status="Pending Owner Approval",
                            reconciled_by=None,
                        )):
                            with self.assertRaises(frappe.ValidationError):
                                brokerage.review_commission_receipt_owner_approval(
                                    name="EGID-RCP-TEST", decision="Approved"
                                )

    def test_finance_reviewer_cannot_self_approve_with_dual_roles(self):
        receipt = SimpleNamespace(
            commission="EGID-COM-TEST",
            reconciliation_status="Reconciled",
            owner_approval_status="Pending Owner Approval",
            reconciled_by="dual-role@example.test",
        )
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Owner", "EGID Finance Officer"}):
            with patch.dict(frappe.session, {"user": "dual-role@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=receipt):
                    with patch("egid_core.api.v1.brokerage._lock_brokerage_commission"):
                        with patch("egid_core.api.v1.brokerage._lock_brokerage_receipt", return_value=SimpleNamespace(
                            commission="EGID-COM-TEST",
                            reconciliation_status="Reconciled",
                            owner_approval_status="Pending Owner Approval",
                            reconciled_by="dual-role@example.test",
                        )):
                            with self.assertRaises(frappe.PermissionError):
                                brokerage.review_commission_receipt_owner_approval(
                                    name="EGID-RCP-TEST", decision="Approved"
                                )

    def test_finance_reconciliation_happens_first_and_does_not_update_ledger(self):
        receipt = MagicMock()
        receipt.name = "EGID-RCP-TEST"
        receipt.commission = "EGID-COM-TEST"
        receipt.reconciliation_status = "Pending Reconciliation"
        receipt.owner_approval_status = "Pending Owner Approval"
        commission = MagicMock()
        commission.name = "EGID-COM-TEST"
        commission.status = "Pending"

        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Finance Officer"}):
            with patch.dict(frappe.session, {"user": "finance-reconcile-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.get_doc", side_effect=[receipt, commission]):
                    with patch("egid_core.api.v1.brokerage._lock_brokerage_commission"):
                        with patch("egid_core.api.v1.brokerage._lock_brokerage_receipt", return_value=SimpleNamespace(
                            commission="EGID-COM-TEST",
                            reconciliation_status="Pending Reconciliation",
                            owner_approval_status="Pending Owner Approval",
                            reconciled_by=None,
                        )):
                            result = brokerage.reconcile_commission_receipt(
                                name=receipt.name, reconciliation_status="Reconciled"
                            )

        self.assertEqual(receipt.reconciliation_status, "Reconciled")
        self.assertEqual(receipt.reconciled_by, "finance-reconcile-test@example.test")
        self.assertEqual(receipt.owner_approval_status, "Pending Owner Approval")
        self.assertEqual(result["commission_status"], "Pending")
        self.assertFalse(result["ledger_updated"])
        receipt.save.assert_called_once_with(ignore_permissions=True)
        commission.save.assert_not_called()

    def test_owner_approval_updates_ledger_only_after_finance_reconciliation(self):
        receipt = MagicMock()
        receipt.name = "EGID-RCP-TEST"
        receipt.commission = "EGID-COM-TEST"
        receipt.reconciliation_status = "Reconciled"
        receipt.owner_approval_status = "Pending Owner Approval"
        commission = MagicMock()
        commission.name = "EGID-COM-TEST"
        commission.commission_amount = 1000
        commission.currency = "EGP"
        commission.status = "Pending"
        commission.erpnext_sales_invoice = None

        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Owner"}):
            with patch.dict(frappe.session, {"user": "egid-owner-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.get_doc", side_effect=[receipt, commission]):
                    with patch("egid_core.api.v1.brokerage._lock_brokerage_commission", return_value={
                        "name": "EGID-COM-TEST", "status": "Pending", "currency": "EGP",
                        "commission_amount": 1000, "erpnext_sales_invoice": None,
                    }):
                        with patch("egid_core.api.v1.brokerage._lock_brokerage_receipt", return_value=SimpleNamespace(
                            commission="EGID-COM-TEST",
                            reconciliation_status="Reconciled",
                            owner_approval_status="Pending Owner Approval",
                            reconciled_by="finance-reviewer@example.test",
                        )):
                            with patch("egid_core.api.v1.brokerage.frappe.db.sql", return_value=[
                                {"amount": 400, "currency": "EGP"},
                            ]):
                                result = brokerage.review_commission_receipt_owner_approval(
                                    name=receipt.name, decision="Approved",
                                    approval_note="Owner reviewed Finance reconciliation.",
                                )

        self.assertEqual(receipt.owner_approval_status, "Approved")
        self.assertEqual(receipt.owner_approved_by, "egid-owner-test@example.test")
        self.assertTrue(receipt.owner_approved_on)
        self.assertEqual(commission.status, "Partially Paid")
        self.assertEqual(result["amount_reconciled"], 400)
        self.assertEqual(result["remaining_balance"], 600)
        receipt.save.assert_called_once_with(ignore_permissions=True)
        commission.save.assert_called_once_with(ignore_permissions=True)

    def test_finance_cannot_reconcile_after_owner_decision(self):
        receipt = SimpleNamespace(
            name="EGID-RCP-TEST",
            commission="EGID-COM-TEST",
            reconciliation_status="Pending Reconciliation",
            owner_approval_status="Approved",
        )
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Finance Officer"}):
            with patch.dict(frappe.session, {"user": "finance-reconcile-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=receipt):
                    with patch("egid_core.api.v1.brokerage._lock_brokerage_commission"):
                        with patch("egid_core.api.v1.brokerage._lock_brokerage_receipt", return_value=SimpleNamespace(
                            commission="EGID-COM-TEST",
                            reconciliation_status="Pending Reconciliation",
                            owner_approval_status="Approved",
                            reconciled_by=None,
                        )):
                            with self.assertRaises(frappe.ValidationError):
                                brokerage.reconcile_commission_receipt(name=receipt.name)

    def test_receipt_exposes_owner_approval_fields_with_read_only_owner_grant(self):
        meta = frappe.get_meta("EGID Brokerage Payment Receipt")
        for fieldname in (
            "owner_approval_status", "owner_approved_by",
            "owner_approved_on", "owner_approval_note",
        ):
            self.assertIsNotNone(meta.get_field(fieldname), fieldname)
        owner_permissions = [
            row for row in meta.permissions
            if row.role == "EGID Owner" and row.permlevel == 1
        ]
        self.assertTrue(owner_permissions)
        self.assertTrue(any(row.read for row in owner_permissions))
        self.assertFalse(any(row.write for row in owner_permissions))

    def test_system_manager_cannot_access_or_record_brokerage_financial_evidence(self):
        from egid_core.permissions import egid_finance_record_has_permission

        with patch("frappe.get_roles", return_value={"System Manager"}):
            self.assertFalse(egid_finance_record_has_permission(
                SimpleNamespace(), "administrator@example.test", "read"
            ))
            with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"System Manager"}):
                with patch.dict(frappe.session, {"user": "administrator@example.test"}):
                    with self.assertRaises(frappe.PermissionError):
                        brokerage.record_commission_receipt(
                            commission="EGID-COM-TEST",
                            amount=100,
                            currency="EGP",
                            confirmation_type="Manual Confirmation",
                            confirmation_note="Attempt by system manager",
                        )

        for doctype in ("EGID Brokerage Commission", "EGID Brokerage Payment Receipt"):
            meta = frappe.get_meta(doctype)
            self.assertFalse(any(row.role == "System Manager" and (row.read or row.write or row.create) for row in meta.permissions))

    def test_owner_with_finance_role_cannot_execute_brokerage_finance_actions(self):
        dual_roles = {"EGID Owner", "EGID Finance Officer"}
        with (
            patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value=dual_roles),
            patch.dict(frappe.session, {"user": "dual-role-finance-test@example.test"}),
            patch("egid_core.api.v1.brokerage.frappe.get_doc") as get_doc,
            patch("egid_core.security.frappe.log_error") as log_error,
        ):
            with self.assertRaises(frappe.PermissionError):
                brokerage.record_commission_receipt(
                    commission="EGID-COM-TEST",
                    amount=100,
                    currency="EGP",
                    confirmation_type="Manual Confirmation",
                    confirmation_note="Dual-role owner attempt",
                )
            with self.assertRaises(frappe.PermissionError):
                brokerage.reconcile_commission_receipt(
                    name="EGID-RCP-TEST", reconciliation_status="Reconciled"
                )
            with self.assertRaises(frappe.PermissionError):
                brokerage.issue_commission_invoice(name="EGID-COM-TEST")
        get_doc.assert_not_called()
        self.assertEqual(log_error.call_count, 3)

    def test_owner_with_finance_role_is_read_only_on_brokerage_financial_records(self):
        from egid_core.permissions import egid_finance_record_has_permission

        doc = SimpleNamespace()
        with patch("frappe.get_roles", return_value={"EGID Owner", "EGID Finance Officer"}):
            self.assertIs(egid_finance_record_has_permission(
                doc, "dual-role-finance-test@example.test", "read"
            ), True)
            self.assertFalse(egid_finance_record_has_permission(
                doc, "dual-role-finance-test@example.test", "write"
            ))
            self.assertFalse(egid_finance_record_has_permission(
                doc, "dual-role-finance-test@example.test", "create"
            ))

    def test_owner_with_finance_role_cannot_create_brokerage_finance_documents(self):
        dual_roles = {"EGID Owner", "EGID Finance Officer"}
        with patch("frappe.get_roles", return_value=dual_roles):
            commission = frappe.get_doc({"doctype": "EGID Brokerage Commission"})
            with self.assertRaises(frappe.PermissionError):
                commission.before_insert()

            receipt = frappe.new_doc("EGID Brokerage Payment Receipt")
            receipt.amount = 1
            receipt.currency = "EGP"
            receipt.commission = "EGID-COM-TEST"
            receipt.confirmation_type = "Manual Confirmation"
            receipt.confirmation_note = "Owner must not create finance records."
            self.assertTrue(receipt.is_new())
            with self.assertRaises(frappe.PermissionError):
                receipt.validate()

    def test_commission_snapshot_fields_cannot_be_changed_after_issue(self):
        from egid_core.egid_brokerage.doctype.egid_brokerage_commission.egid_brokerage_commission import (
            EGIDBrokerageCommission,
        )

        previous = SimpleNamespace(
            deal="EGID-DAL-00001",
            base_amount=1000,
            commission_basis="Percentage",
            commission_value_snapshot=2.5,
            commission_amount=25,
            currency="EGP",
            status="Pending",
        )
        current = SimpleNamespace(
            deal="EGID-DAL-00001",
            base_amount=1000,
            commission_basis="Percentage",
            commission_value_snapshot=1.0,
            commission_amount=10,
            currency="EGP",
            status="Pending",
            is_new=lambda: False,
            get_doc_before_save=lambda: previous,
        )
        with (
            patch.dict(frappe.session, {"user": "finance-snapshot-test@example.test"}),
            patch("frappe.get_roles", return_value={"EGID Finance Officer"}),
        ):
            with self.assertRaises(frappe.ValidationError):
                EGIDBrokerageCommission.validate(current)

    def test_only_one_commission_can_be_created_for_a_deal(self):
        from egid_core.egid_brokerage.doctype.egid_brokerage_commission.egid_brokerage_commission import (
            EGIDBrokerageCommission,
        )

        doc = SimpleNamespace(deal="EGID-DAL-00001")
        with patch.dict(frappe.session, {"user": "finance-test@example.test"}), patch(
            "egid_core.egid_brokerage.doctype.egid_brokerage_commission.egid_brokerage_commission.frappe.get_roles",
            return_value={"EGID Finance Officer"},
        ):
            with patch(
                "egid_core.egid_brokerage.doctype.egid_brokerage_commission.egid_brokerage_commission.frappe.db.exists",
                return_value="EGID-COM-00001",
            ):
                with self.assertRaises(frappe.ValidationError):
                    EGIDBrokerageCommission.before_insert(doc)

    def test_commission_deal_link_is_unique_in_doctype_schema(self):
        field = frappe.get_meta("EGID Brokerage Commission").get_field("deal")
        self.assertIsNotNone(field)
        self.assertTrue(field.unique)
