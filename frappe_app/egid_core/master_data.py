"""ERPNext customers, and the bank and tax data of suppliers, change only through their approved EGID record.

The guards run on every save, whoever makes it and from wherever: a form, the API, an import, or another app.
"""
import frappe
from frappe import _
from frappe.utils import flt

FLAG = "egid_master_data_action"
BANK_IDENTITY = ("account_name", "bank", "iban", "bank_account_no", "branch_code", "party_type", "party", "is_company_account", "is_default", "disabled")

PAYEE = ("bank", "iban", "bank_account_no", "branch_code")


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


def approval_state(account):
    """Being on file proves nothing. Only an applied EGID Supplier Change that still says the same as the account does."""
    if account.disabled:
        return "Closed"
    change = frappe.db.get_value("EGID Supplier Change", {
        "applied_account": account.name, "supplier": account.party, "status": "Applied", "change_type": "Bank Account"},
        ["new_bank", "new_iban", "new_account_no", "new_branch_code"], as_dict=True)
    if not change:
        return "Never Approved"
    same = all((change["new_" + field] or "") == (account[source] or "") for field, source in
               (("bank", "bank"), ("iban", "iban"), ("account_no", "bank_account_no"), ("branch_code", "branch_code")))
    return "Approved" if same else "Changed After Approval"


def _check_payee(supplier, name):
    if not supplier or not name:
        frappe.throw(_("A payment to a supplier needs the supplier and its approved bank account."), frappe.PermissionError)
    # Locked until this payment is stored, so a change of the account comes wholly before it or wholly after it.
    account = frappe.db.get_value("Bank Account", name, ["name", "party_type", "party", "disabled", *PAYEE], as_dict=True, for_update=True)
    if not account or (account.party_type, account.party) != ("Supplier", supplier) or approval_state(account) != "Approved":
        frappe.throw(_("This bank account is not an approved account of this supplier."), frappe.PermissionError)


def _show_payee(doc):
    """The request shows the approved data itself, whatever somebody typed into it."""
    account = frappe.db.get_value("Bank Account", doc.bank_account, PAYEE, as_dict=True)
    if doc.docstatus == 0:
        doc.update(account)
    elif any((doc.get(field) or "") != (account[field] or "") for field in PAYEE):
        _refuse()


def guard_payment(doc, method=None):
    """Money goes to a supplier only through its approved account. Runs on every save, on submitting, and on a change after it."""
    if doc.doctype == "Purchase Invoice":
        if doc.is_paid and not doc.is_return:
            frappe.throw(_("Pay a supplier through a payment entry that names its approved bank account."), frappe.PermissionError)
    elif doc.doctype == "Payment Order":
        for row in doc.references:
            _check_payee(row.supplier, row.bank_account)
    elif doc.doctype == "Journal Entry":
        _guard_journal(doc)
    elif doc.party_type == "Supplier" and doc.doctype == "Payment Request":
        _check_payee(doc.party, doc.bank_account)
        _show_payee(doc)
    elif doc.party_type == "Supplier" and (doc.payment_type == "Pay" or doc.party_bank_account):
        _check_payee(doc.party, doc.party_bank_account)


def _guard_journal(doc):
    """A journal entry pays when a supplier's row is debited and a bank or cash account is credited. Others need no bank account."""
    if not any(row.party_type == "Supplier" for row in doc.accounts):
        return
    amounts = [flt(row.debit_in_account_currency) - flt(row.credit_in_account_currency) for row in doc.accounts]
    money = set(frappe.get_all("Account", {"name": ["in", [row.account for row in doc.accounts]], "account_type": ["in", ["Bank", "Cash"]]}, pluck="name"))
    pays = any(row.account in money and amount < 0 for row, amount in zip(doc.accounts, amounts, strict=True))
    for row, amount in zip(doc.accounts, amounts, strict=True):
        if row.party_type != "Supplier":
            if row.bank_account and not frappe.db.get_value("Bank Account", row.bank_account, "is_company_account"):
                frappe.throw(_("This bank account is not an approved account of this supplier."), frappe.PermissionError)
            continue
        if not row.bank_account and doc.get("payment_order"):  # ERPNext leaves it out when it writes the entry of a payment order
            row.bank_account = frappe.db.get_value("Payment Order Reference", {
                "parent": doc.payment_order, "supplier": row.party, "reference_doctype": row.reference_type, "reference_name": row.reference_name}, "bank_account")
        if row.bank_account or (pays and amount > 0):
            _check_payee(row.party, row.bank_account)


def _refuse():
    frappe.throw(_("The bank and tax data of a supplier change only through an approved EGID Supplier Change."), frappe.PermissionError)
