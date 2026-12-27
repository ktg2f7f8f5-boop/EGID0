import re

import frappe
from frappe import _

from egid_core.egid_projects.controlled_record import ControlledRecord
from egid_core.master_data import needs_release
from egid_core.security import record_refusal


class EGIDPaymentRelease(ControlledRecord):
    """Money that leaves for anybody but a supplier: an accountant drafts the entry, finance asks, a second officer checks, the owner decides, the server submits it."""

    WORKFLOW_FIELDS = (
        "status", "amount", "currency", "content", "seal", "submitted_by", "submitted_on", "reviewed_by", "reviewed_on", "review_note", "decided_by", "decided_on",
        "decision_note", "paid_by", "paid_on", "closed_by", "closing_note")

    def require_editor(self, action):
        from egid_core.security import require_finance_operator

        return require_finance_operator(action)

    def check(self, voucher=None):
        for field in ("receiver_name", "receiver_account", "evidence_reference"):
            self.set(field, " ".join((self.get(field) or "").split()))
        voucher = voucher or frappe.get_doc(self.voucher_type, self.voucher_no)
        if voucher.docstatus != 0 or voucher.company != self.company:
            frappe.throw(_("Choose a draft of this company that is not submitted."))
        if not needs_release(voucher):
            frappe.throw(_("No money leaves our accounts with this document, or it is a transfer between them. It needs no release."))
        self.check_receiver(voucher)

    def check_receiver(self, voucher):
        """A supplier is paid through its own request, where the account was approved. Another party type or another name does not open a second way."""
        names = {name.strip().lower() for name in (self.receiver_name, voucher.get("party_name"), voucher.get("pay_to_recd_from"), voucher.get("party")) if name}
        written = frappe.db.get_value("Bank Account", voucher.get("party_bank_account"), ["iban", "bank_account_no"]) if voucher.get("party_bank_account") else None
        numbers = {re.sub(r"\W", "", number or "").upper() for number in (self.receiver_account, *(written or ()))} - {"", "CASH"}
        tax = voucher.get("party_type") == "Customer" and frappe.db.get_value("Customer", voucher.party, "tax_id")
        supplier = frappe.db.sql("select name from tabSupplier where lower(name) in %(names)s or lower(trim(supplier_name)) in %(names)s limit 1", {"names": tuple(names)})
        account = numbers and frappe.db.sql("""select name from `tabBank Account` where party_type = 'Supplier' and (regexp_replace(upper(ifnull(iban, '')), '[^A-Z0-9]', '') in %(numbers)s
            or regexp_replace(upper(ifnull(bank_account_no, '')), '[^A-Z0-9]', '') in %(numbers)s) limit 1""", {"numbers": tuple(numbers)})
        if supplier or account or (tax and frappe.db.exists("Supplier", {"tax_id": tax})):
            record_refusal("payment_release", "the receiver is a supplier", self)
            frappe.throw(_("This receiver is a supplier. Pay a supplier through an EGID Supplier Payment."), frappe.PermissionError)
