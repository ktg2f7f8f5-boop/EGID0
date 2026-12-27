import frappe
from frappe import _
from frappe.utils import flt

from egid_core.egid_projects.controlled_record import ControlledRecord
from egid_core.master_data import require_our_account


class EGIDSupplierPayment(ControlledRecord):
    """A payment to a supplier: finance writes it, a second finance officer checks it, the owner decides, and the server alone books it."""

    WORKFLOW_FIELDS = (
        "status", "currency", "payee_account", "payee_bank", "payee_iban", "payee_account_no", "submitted_by", "submitted_on", "reviewed_by", "reviewed_on",
        "review_note", "decided_by", "decided_on", "decision_note", "paid_by", "paid_on", "payment_entry", "closed_by", "closing_note")

    def require_editor(self, action):
        from egid_core.security import require_finance_operator

        return require_finance_operator(action)

    def check(self, for_update=False):
        if flt(self.amount) <= 0:
            frappe.throw(_("Write an amount above zero."))
        ours = frappe.db.get_value("Bank Account", self.our_account, ["is_company_account", "company", "account", "disabled"], as_dict=True, for_update=for_update)
        currency = frappe.db.get_value("Company", self.company, "default_currency")
        if not ours or not ours.is_company_account or ours.company != self.company or ours.disabled or not ours.account:
            frappe.throw(_("Choose an open bank account of our own company."))
        require_our_account(self.our_account)
        if frappe.db.get_value("Account", ours.account, "account_currency") != currency:
            frappe.throw(_("Only payments in the company's currency are supported."))
        if self.purchase_invoice:
            invoice = frappe.db.get_value("Purchase Invoice", self.purchase_invoice, ["docstatus", "supplier", "company", "currency", "outstanding_amount"], as_dict=True, for_update=for_update)
            if not invoice or invoice.docstatus != 1 or (invoice.supplier, invoice.company, invoice.currency) != (self.supplier, self.company, currency):
                frappe.throw(_("Choose a submitted invoice of this supplier and this company, in the company's currency."))
            if flt(self.amount, 2) > flt(invoice.outstanding_amount, 2):
                frappe.throw(_("The amount is more than what is still owed on this invoice."))
        return currency
