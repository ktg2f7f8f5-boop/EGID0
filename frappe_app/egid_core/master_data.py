"""ERPNext customers, and the bank and tax data of suppliers, change only through their approved EGID record.

The guards run on every save, whoever makes it and from wherever: a form, the API, an import, or another app.
"""
import frappe
from frappe import _

FLAG = "egid_master_data_action"
BANK_IDENTITY = ("account_name", "bank", "iban", "bank_account_no", "branch_code", "party_type", "party", "is_company_account", "is_default", "disabled")


def _approved():
    return bool(frappe.flags.get(FLAG))


def guard_customer(doc, method=None):
    if not _approved():
        frappe.throw(_("An ERPNext customer is created only from an approved EGID Customer Request."), frappe.PermissionError)


def guard_supplier(doc, method=None):
    before = doc.get_doc_before_save()
    if not _approved() and (doc.tax_id or "") != ((before and before.tax_id) or ""):
        _refuse()


def guard_bank_account(doc, method=None):
    before = doc.get_doc_before_save()
    if _approved() or "Supplier" not in (doc.party_type, before and before.party_type):
        return
    if before is None or any((doc.get(field) or "") != (before.get(field) or "") for field in BANK_IDENTITY):
        _refuse()


def guard_bank_account_delete(doc, method=None):
    if doc.party_type == "Supplier" and not _approved():
        _refuse()


def guard_merge(doc, method=None, old=None, new=None, merge=False):
    """Joining two records moves the bank accounts of one to the other."""
    if merge and (doc.doctype != "Bank Account" or "Supplier" in (doc.party_type, frappe.db.get_value("Bank Account", new, "party_type"))):
        frappe.throw(_("These records cannot be merged."), frappe.PermissionError)


def guard_payment(doc, method=None):
    """A payment names only an account of that supplier that is approved and open. It runs again when the payment is submitted."""
    if doc.doctype == "Payment Order":
        named = [(row.supplier, row.bank_account, False) for row in doc.references if row.supplier]
    elif doc.doctype == "Journal Entry":
        named = [(row.party, row.bank_account, True) for row in doc.accounts if row.party_type == "Supplier"]  # the row may name our own account
    elif doc.party_type != "Supplier":
        return
    elif doc.doctype == "Payment Request":
        named = [(doc.party, doc.bank_account, doc.payment_request_type != "Outward")]
    else:
        named = [(doc.party, doc.party_bank_account, False)]
    for supplier, account, may_be_ours in named:
        row = account and frappe.db.get_value("Bank Account", account, ["party_type", "party", "disabled", "is_company_account"], as_dict=True)
        if account and not (row and not row.disabled and ((row.party_type, row.party) == ("Supplier", supplier) or (may_be_ours and row.is_company_account))):
            frappe.throw(_("This bank account is not an approved account of this supplier."), frappe.PermissionError)


def _refuse():
    frappe.throw(_("The bank and tax data of a supplier change only through an approved EGID Supplier Change."), frappe.PermissionError)
