import re

import frappe
from frappe import _

from egid_core.egid_finance.doctype.egid_supplier_change.egid_supplier_change import is_iban
from egid_core.egid_projects.controlled_record import ControlledRecord

NEW_FIELDS = ("new_bank", "new_account_name", "new_iban", "new_account_no", "new_branch_code", "new_currency", "use_ledger")
WRITTEN = ("New Account", "Change Account")  # the only two kinds that bring new data


class EGIDCompanyBankChange(ControlledRecord):
    """One of our own bank accounts: finance asks, a verification officer checks it against the bank's paper, the owner decides, the server writes."""

    WORKFLOW_FIELDS = (
        "status", "new_ledger", "old_account", "old_bank", "old_iban", "old_account_no", "old_branch_code", "old_currency", "old_ledger", "old_is_default",
        "old_disabled", "old_default_account", "submitted_by", "submitted_on", "reviewed_by", "reviewed_on", "review_note", "decided_by", "decided_on",
        "decision_note", "applied_account")

    def require_editor(self, action):
        from egid_core.security import require_finance_operator

        return require_finance_operator(action)

    def check(self):
        if self.change_type == "New Account":
            self.bank_account = None
        else:
            self.check_account()
        if self.change_type not in WRITTEN:
            self.update({**dict.fromkeys(NEW_FIELDS), "new_is_default": 0})
            return
        self.new_iban = re.sub(r"\s", "", self.new_iban or "").upper()
        self.new_account_no = (self.new_account_no or "").strip()
        self.new_branch_code = (self.new_branch_code or "").strip()
        if not (self.new_bank and (self.new_account_name or "").strip() and self.new_currency and (self.new_iban or self.new_account_no)):
            frappe.throw(_("Write the bank, the account name, the currency, and the IBAN or the account number."))
        if self.new_iban and not is_iban(self.new_iban):
            frappe.throw(_("This IBAN is not correct. Check every digit."))
        if self.new_iban and frappe.db.exists("Bank Account", {"iban": self.new_iban, "disabled": 0, "name": ["!=", self.bank_account or ""]}):
            frappe.throw(_("Another open bank account has this IBAN."))
        if self.use_ledger:
            self.check_ledger()

    def check_account(self):
        account = frappe.db.get_value("Bank Account", self.bank_account, ["is_company_account", "company", "disabled"], as_dict=True)
        if not account or not account.is_company_account or account.company != self.company:
            frappe.throw(_("Choose a bank account of this company."))
        if self.change_type != "Delete" and bool(account.disabled) != (self.change_type == "Enable Again"):
            frappe.throw(_("This bank account is closed.") if account.disabled else _("This bank account is open already."))

    def check_ledger(self):
        from egid_core.api.v1.company_accounts import free_ledger_rows

        ledger = next((row for row in free_ledger_rows(self.company) if row.name == self.use_ledger), None)
        if not ledger:
            frappe.throw(_("Choose a bank ledger of this company that no other bank account uses."))
        if ledger.account_currency != self.new_currency:
            frappe.throw(_("The currency of the ledger is {0}.").format(ledger.account_currency))
