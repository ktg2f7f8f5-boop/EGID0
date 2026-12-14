from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core.api.v1 import brokerage


class TestEGIDBrokerageWorkflow(FrappeTestCase):
    def _offer(self):
        offer = MagicMock()
        offer.name = "EGID-OFR-TEST"
        offer.status = "Submitted"
        offer.brokerage_case = "EGID-CASE-TEST"
        offer.accepted_on = None
        return offer

    def test_acceptance_locks_case_then_checks_for_existing_accepted_offer(self):
        offer = self._offer()
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Brokerage Officer"}):
            with patch.dict(frappe.session, {"user": "brokerage-workflow-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=offer):
                    with patch("egid_core.api.v1.brokerage.frappe.db.sql", side_effect=[[{"name": offer.brokerage_case}], [{"name": offer.name, "status": "Submitted", "brokerage_case": offer.brokerage_case}], []]) as sql:
                        with patch("egid_core.api.v1.brokerage.frappe.utils.now_datetime", return_value="2026-12-14 20:00:00"):
                            with patch.object(offer, "save") as save:
                                result = brokerage.transition_offer(offer.name, "Accepted")

        self.assertEqual(result["status"], "Accepted")
        self.assertEqual(offer.accepted_on, "2026-12-14 20:00:00")
        self.assertEqual(sql.call_count, 3)
        self.assertIn("tabEGID Brokerage Case", sql.call_args_list[0].args[0])
        self.assertIn("FOR UPDATE", sql.call_args_list[0].args[0])
        self.assertIn("tabEGID Brokerage Offer", sql.call_args_list[1].args[0])
        self.assertIn("FOR UPDATE", sql.call_args_list[1].args[0])
        save.assert_called_once()

    def test_acceptance_is_rejected_when_case_already_has_accepted_offer(self):
        offer = self._offer()
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Brokerage Officer"}):
            with patch.dict(frappe.session, {"user": "brokerage-workflow-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=offer):
                    with patch(
                        "egid_core.api.v1.brokerage.frappe.db.sql",
                        side_effect=[[{"name": offer.brokerage_case}], [{"name": offer.name, "status": "Submitted", "brokerage_case": offer.brokerage_case}], [{"name": "EGID-OFR-OTHER"}]],
                    ) as sql:
                        with patch.object(offer, "save") as save:
                            with self.assertRaises(frappe.ValidationError):
                                brokerage.transition_offer(offer.name, "Accepted")

        self.assertEqual(sql.call_count, 3)
        save.assert_not_called()

    def test_offer_transition_rejects_stale_orm_status_after_row_lock(self):
        offer = self._offer()
        locked_offer = {"name": offer.name, "status": "Withdrawn", "brokerage_case": offer.brokerage_case}
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Brokerage Officer"}):
            with patch.dict(frappe.session, {"user": "brokerage-workflow-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=offer):
                    with patch("egid_core.api.v1.brokerage.frappe.db.sql", side_effect=[[{"name": offer.brokerage_case}], [locked_offer]]) as sql:
                        with patch.object(offer, "save") as save:
                            with self.assertRaises(frappe.ValidationError):
                                brokerage.transition_offer(offer.name, "Accepted")
        self.assertEqual(sql.call_count, 2)
        self.assertIn("FOR UPDATE", sql.call_args_list[0].args[0])
        self.assertIn("FOR UPDATE", sql.call_args_list[1].args[0])
        save.assert_not_called()

    def test_complete_deal_locks_and_uses_current_deal_state(self):
        deal = MagicMock()
        deal.name = "EGID-DAL-TEST"
        deal.status = "Pending"
        deal.mandate = "EGID-MAN-TEST"
        deal.brokerage_case = "EGID-CASE-TEST"
        mandate = MagicMock()
        case = MagicMock()
        locked = {
            "name": deal.name,
            "status": "Pending",
            "mandate": deal.mandate,
            "brokerage_case": deal.brokerage_case,
        }
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Brokerage Officer"}):
            with patch.dict(frappe.session, {"user": "brokerage-workflow-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.db.sql", return_value=[locked]) as sql:
                    with patch("egid_core.api.v1.brokerage.frappe.get_doc", side_effect=[deal, mandate, case]):
                        with patch("egid_core.api.v1.brokerage.frappe.utils.now_datetime", return_value="2026-12-14 20:00:00"):
                            with patch("egid_core.api.v1.brokerage._save_workflow_action", return_value={"name": deal.name, "status": "Completed"}) as save_action:
                                result = brokerage.complete_deal(deal.name, "AGREEMENT-001")

        self.assertEqual(result["status"], "Completed")
        self.assertEqual(deal.status, "Completed")
        self.assertEqual(deal.agreement_reference, "AGREEMENT-001")
        self.assertEqual(mandate.status, "Completed")
        self.assertEqual(case.status, "Won")
        self.assertIn("FOR UPDATE", sql.call_args.args[0])
        self.assertEqual(sql.call_count, 1)
        save_action.assert_called_once_with(deal)
        mandate.save.assert_called_once()
        case.save.assert_called_once()

    def test_complete_deal_rejects_stale_pending_orm_snapshot(self):
        deal = MagicMock()
        deal.name = "EGID-DAL-TEST"
        deal.status = "Pending"  # Simulate a stale ORM snapshot.
        deal.mandate = "EGID-MAN-TEST"
        deal.brokerage_case = "EGID-CASE-TEST"
        locked = {
            "name": deal.name,
            "status": "Completed",
            "mandate": deal.mandate,
            "brokerage_case": deal.brokerage_case,
        }
        with patch("egid_core.api.v1.brokerage.frappe.get_roles", return_value={"EGID Brokerage Officer"}):
            with patch.dict(frappe.session, {"user": "brokerage-workflow-test@example.test"}):
                with patch("egid_core.api.v1.brokerage.frappe.db.sql", return_value=[locked]) as sql:
                    with patch("egid_core.api.v1.brokerage.frappe.get_doc", return_value=deal):
                        with patch("egid_core.api.v1.brokerage._save_workflow_action") as save_action:
                            with self.assertRaises(frappe.ValidationError):
                                brokerage.complete_deal(deal.name, "AGREEMENT-001")

        self.assertIn("FOR UPDATE", sql.call_args.args[0])
        save_action.assert_not_called()

    def test_deal_cannot_be_created_twice_for_the_same_accepted_offer(self):
        from types import SimpleNamespace
        from egid_core.egid_brokerage.doctype.egid_brokerage_deal.egid_brokerage_deal import (
            EGIDBrokerageDeal,
        )

        deal = SimpleNamespace(accepted_offer="EGID-OFR-TEST")
        with patch(
            "egid_core.egid_brokerage.doctype.egid_brokerage_deal.egid_brokerage_deal.frappe.db.exists",
            return_value="EGID-DAL-EXISTING",
        ):
            with self.assertRaises(frappe.ValidationError):
                EGIDBrokerageDeal.before_insert(deal)

    def test_accepted_offer_link_is_unique_in_deal_schema(self):
        field = frappe.get_meta("EGID Brokerage Deal").get_field("accepted_offer")
        self.assertIsNotNone(field)
        self.assertTrue(field.unique)

    def test_system_manager_cannot_create_commission_receipt_directly(self):
        from types import SimpleNamespace
        from egid_core.egid_brokerage.doctype.egid_brokerage_payment_receipt.egid_brokerage_payment_receipt import (
            EGIDBrokeragePaymentReceipt,
        )

        receipt = SimpleNamespace(
            receipt_reference="EGID-RCP-TEST",
            amount=1,
            evidence_file=None,
            is_new=lambda: True,
            confirmation_type="Manual Confirmation",
            confirmation_note="Attempt to bypass the finance-only workflow.",
        )
        with patch(
            "egid_core.egid_brokerage.doctype.egid_brokerage_payment_receipt.egid_brokerage_payment_receipt.frappe.get_roles",
            return_value={"System Manager"},
        ):
            with self.assertRaises(frappe.PermissionError):
                EGIDBrokeragePaymentReceipt.validate(receipt)

    def test_system_manager_cannot_issue_commission_directly(self):
        from types import SimpleNamespace
        from egid_core.egid_brokerage.doctype.egid_brokerage_commission.egid_brokerage_commission import (
            EGIDBrokerageCommission,
        )

        commission = SimpleNamespace(deal="EGID-DAL-TEST")
        with patch(
            "egid_core.egid_brokerage.doctype.egid_brokerage_commission.egid_brokerage_commission.frappe.get_roles",
            return_value={"System Manager"},
        ):
            with self.assertRaises(frappe.PermissionError):
                EGIDBrokerageCommission.before_insert(commission)
