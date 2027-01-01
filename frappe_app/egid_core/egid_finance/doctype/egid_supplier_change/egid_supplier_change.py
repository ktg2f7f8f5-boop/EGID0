import re

import frappe
from frappe import _

from egid_core.egid_projects.controlled_record import ControlledRecord

BANK_FIELDS = ("new_bank", "new_account_name", "new_iban", "new_account_no", "new_branch_code")


def is_iban(value):
    """The length and the check digits of an IBAN, so that one wrong digit is refused."""
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", value) or (value.startswith("EG") and len(value) != 29):
        return False
    return int("".join(str(int(mark, 36)) for mark in value[4:] + value[:4])) % 97 == 1


class EGIDSupplierChange(ControlledRecord):
    """Bank and tax data of a supplier: finance writes it, verification calls the number we already had, the owner decides."""

    WORKFLOW_FIELDS = (
        "status", "old_account", "old_bank", "old_iban", "old_account_no", "old_branch_code", "old_tax_id",
        "verified_through", "trusted_contact", "trusted_number", "exception_reason", "exception_evidence",
        "reviewed_by", "reviewed_on", "review_note", "second_reviewed_by", "second_reviewed_on", "second_review_note",
        "submitted_by", "submitted_on", "decided_by", "decided_on", "decision_note", "applied_account")

    def require_editor(self, action):
        from egid_core.security import require_finance_operator

        return require_finance_operator(action)

    def check(self):
        if self.change_type == "Tax Number":
            self.update(dict.fromkeys(BANK_FIELDS))
            self.new_tax_id = (self.new_tax_id or "").strip()
            if not self.new_tax_id:
                frappe.throw(_("Write the new tax number."))
            return
        self.new_tax_id = None
        self.new_iban = re.sub(r"\s", "", self.new_iban or "").upper()
        self.new_account_no = (self.new_account_no or "").strip()
        if not (self.new_bank and (self.new_account_name or "").strip() and (self.new_iban or self.new_account_no)):
            frappe.throw(_("Write the bank, the account name, and the IBAN or the account number."))
        if self.new_iban and not is_iban(self.new_iban):
            frappe.throw(_("This IBAN is not correct. Check every digit."))
