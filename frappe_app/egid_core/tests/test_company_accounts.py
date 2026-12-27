"""Our own bank accounts: the shape of an approval. Every way to pay is tried in company_bank_acceptance, with a company and its books."""
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from egid_core import master_data
from egid_core.api.v1 import company_accounts as api

APPROVED = {"bank": "B", "iban": "I", "bank_account_no": "1", "branch_code": None, "account": "L", "company": "C", "is_company_account": 1, "disabled": 0, "name": "A"}


class TestCompanyAccounts(FrappeTestCase):
    def _state(self, account=None, currency="EGP", **change):
        row = frappe._dict({"change_type": "New Account", "applied_account": "A", "company": "C", "new_bank": "B", "new_iban": "I", "new_account_no": "1", "new_branch_code": "",
                            "new_ledger": "L", "new_currency": "EGP", **change})
        with patch.object(frappe.db, "sql", return_value=[row] if change.get("change_type", "x") else []), patch.object(frappe.db, "get_value", return_value=currency):
            return master_data.our_state(frappe._dict({**APPROVED, **(account or {})}))

    def test_an_account_is_approved_only_while_it_says_what_was_approved(self):
        self.assertEqual(self._state(), "Approved")
        self.assertEqual(self._state(change_type=None), "Never Approved")
        for field, value in (("bank", "X"), ("iban", "X"), ("bank_account_no", "2"), ("branch_code", "9"), ("account", "X"), ("company", "X"), ("disabled", 1), ("is_company_account", 0)):
            self.assertEqual(self._state({field: value}), "Changed After Approval", field)
        self.assertEqual(self._state(currency="USD"), "Changed After Approval")

    def test_a_replaced_or_disabled_account_is_closed_and_cannot_be_opened_in_the_database(self):
        for change in ({"change_type": "Disable"}, {"change_type": "Change Account", "applied_account": "NEW"}):
            self.assertEqual(self._state({"disabled": 1}, **change), "Closed")
            self.assertEqual(self._state({"disabled": 0}, **change), "Changed After Approval")

    def test_every_step_belongs_to_one_role(self):
        for step in (api.submit_company_bank_change, api.review_company_bank_change, api.decide_company_bank_change):
            args = () if step is api.submit_company_bank_change else ("Approved", "x")
            for user in ("Guest", "Administrator"):
                frappe.set_user(user)
                self.addCleanup(frappe.set_user, "Administrator")
                with self.assertRaises(frappe.PermissionError):
                    step("none", *args)
        frappe.set_user("Administrator")

    def test_the_last_gate_stands_on_every_ledger_entry(self):
        self.assertIn("egid_core.master_data.guard_ledger_entry", frappe.get_hooks("doc_events")["GL Entry"]["validate"])
        entry = frappe._dict({"account": "L", "voucher_type": "Sales Invoice", "credit": 5, "debit": 0, "flags": frappe._dict()})
        for state, refused in ((None, False), ("Approved", False), ("Closed", True), ("Never Approved", True), ("Changed After Approval", True), ("No Bank Account", True)):
            with patch.object(master_data, "ledger_state", return_value=state):
                if refused:
                    self.assertRaises(frappe.PermissionError, master_data.guard_ledger_entry, entry)
                else:
                    master_data.guard_ledger_entry(entry)
                master_data.guard_ledger_entry(frappe._dict(entry, is_cancelled=1))  # a payment from before can always be cancelled
