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
                    with patch("egid_core.api.v1.brokerage.frappe.db.sql", side_effect=[[], []]) as sql:
                        with patch("egid_core.api.v1.brokerage.frappe.utils.now_datetime", return_value="2026-12-14 20:00:00"):
                            with patch.object(offer, "save") as save:
                                result = brokerage.transition_offer(offer.name, "Accepted")

        self.assertEqual(result["status"], "Accepted")
        self.assertEqual(offer.accepted_on, "2026-12-14 20:00:00")
        self.assertEqual(sql.call_count, 2)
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
                        side_effect=[[], [{"name": "EGID-OFR-OTHER"}]],
                    ):
                        with patch.object(offer, "save") as save:
                            with self.assertRaises(frappe.ValidationError):
                                brokerage.transition_offer(offer.name, "Accepted")

        save.assert_not_called()
