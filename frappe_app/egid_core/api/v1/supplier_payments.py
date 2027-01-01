"""Paying a supplier: one finance officer asks, a second one checks, the owner decides, and only the server writes to ERPNext.

Nobody needs rights on the chart of accounts for it. The ledgers come from our bank account and from the supplier.
"""
from contextlib import contextmanager

import frappe
from frappe import _
from frappe.utils import flt, now, now_datetime, nowdate

from egid_core.api.v1.contracting import _decision, _different, _load, _reason
from egid_core.api.v1.master_data import _save, _wait_for
from egid_core.master_data import PAYING, approved_account
from egid_core.security import record_refusal, require_finance_operator, require_owner_approver
from egid_core.workflow_flags import preserve_workflow_flags

PAYMENT = "EGID Supplier Payment"
LIVE = ("Awaiting Review", "Awaiting Owner", "Approved")


@frappe.whitelist(methods=["POST"])
def submit_supplier_payment(name):
    user = require_finance_operator("supplier_payment_submit")
    _wait_for("Supplier", PAYMENT, "supplier", name)  # two requests for one supplier are compared one after the other
    doc = _load(PAYMENT, name, "Draft")
    currency = doc.check(for_update=True)
    payee = approved_account(doc.supplier)
    same = {"purchase_invoice": doc.purchase_invoice} if doc.purchase_invoice else {"evidence_reference": doc.evidence_reference}
    states = LIVE if doc.purchase_invoice else (*LIVE, "Paid")  # an invoice may be paid in parts; other papers are paid once
    other = frappe.db.get_value(PAYMENT, {"supplier": doc.supplier, "status": ["in", states], "name": ["!=", doc.name], **same}, for_update=True)
    if other:
        frappe.throw(_("There is already a payment for the same paper: {0}.").format(other))
    return _save(doc, status="Awaiting Review", currency=currency, submitted_by=user, submitted_on=now_datetime(),
                 payee_account=payee.name, payee_bank=payee.bank, payee_iban=payee.iban, payee_account_no=payee.bank_account_no)


@frappe.whitelist(methods=["POST"])
def review_supplier_payment(name, decision, note):
    user = require_finance_operator("supplier_payment_review")
    doc = _load(PAYMENT, name, "Awaiting Review")
    _different(user, doc.owner, doc.submitted_by)
    return _save(doc, status="Awaiting Owner" if _decision(decision, "Approved", "Rejected") == "Approved" else "Rejected",
                 reviewed_by=user, reviewed_on=now_datetime(), review_note=_reason(note))


@frappe.whitelist(methods=["POST"])
def decide_supplier_payment(name, decision, note):
    user = require_owner_approver("supplier_payment_decision")
    doc = _load(PAYMENT, name, "Awaiting Owner")
    _different(user, doc.owner, doc.submitted_by, doc.reviewed_by)
    return _save(doc, status=_decision(decision, "Approved", "Rejected"), decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))


@frappe.whitelist(methods=["POST"])
def withdraw_supplier_payment(name, note):
    """Before it is paid, finance may take it back, for example because the supplier's account has changed."""
    user = require_finance_operator("supplier_payment_withdraw")
    return _save(_load(PAYMENT, name, *LIVE), status="Withdrawn", closed_by=user, closing_note=_reason(note))


@frappe.whitelist(methods=["POST"])
def pay_supplier(name):
    """Books an approved payment, once. Asked again, it answers with the payment that is already there."""
    user = require_finance_operator("supplier_payment_execute")
    doc = _load(PAYMENT, name, "Approved", "Paid")
    if doc.status == "Paid":
        return {"name": doc.name, "status": doc.status, "payment_entry": doc.payment_entry, "already_paid": True}
    doc.check(for_update=True)
    if approved_account(doc.supplier).name != doc.payee_account:
        record_refusal("pay_supplier", "the approved account changed", doc)
        frappe.throw(_("The supplier's bank account changed after this payment was approved. Withdraw it and write a new one."), frappe.PermissionError)
    with _server_books():
        entry = _entry(doc, user)
        entry.insert()
        entry.submit()
    return {**_save(doc, status="Paid", paid_by=user, paid_on=now_datetime(), payment_entry=entry.name), "payment_entry": entry.name}


@frappe.whitelist(methods=["POST"])
def reverse_supplier_payment(name, note):
    """A wrong booking is cancelled only by the owner's decision. ERPNext keeps both the entry and its reversal."""
    user = require_owner_approver("supplier_payment_reverse")
    doc = _load(PAYMENT, name, "Paid")
    note = _reason(note)
    with _server_books():
        frappe.get_doc("Payment Entry", doc.payment_entry).cancel()
    return _save(doc, status="Reversed", closed_by=user, closing_note=note)


@contextmanager
def _server_books():
    """ERPNext asks for rights on the chart of accounts while it books. The server has them for these lines only, and the person never does."""
    person = frappe.session.user
    with preserve_workflow_flags(PAYING):
        frappe.session.user = "Administrator"
        try:
            yield
        finally:
            frappe.session.user = person


def _entry(doc, user):
    from erpnext.accounts.party import get_party_account

    invoice = doc.purchase_invoice and frappe.db.get_value("Purchase Invoice", doc.purchase_invoice, ["credit_to", "grand_total", "outstanding_amount", "bill_no", "due_date"], as_dict=True)
    entry = frappe.get_doc({
        "doctype": "Payment Entry", "payment_type": "Pay", "company": doc.company, "posting_date": nowdate(), "party_type": "Supplier", "party": doc.supplier,
        "bank_account": doc.our_account, "party_bank_account": doc.payee_account, "paid_from": frappe.db.get_value("Bank Account", doc.our_account, "account"),
        "paid_to": invoice.credit_to if invoice else get_party_account("Supplier", doc.supplier, doc.company), "paid_amount": flt(doc.amount), "received_amount": flt(doc.amount),
        "source_exchange_rate": 1, "target_exchange_rate": 1, "reference_no": doc.name, "reference_date": nowdate(), "custom_remarks": 1,
        "remarks": f"{doc.name} · {doc.evidence_reference}",
        "references": [{"reference_doctype": "Purchase Invoice", "reference_name": doc.purchase_invoice, "bill_no": invoice.bill_no, "due_date": invoice.due_date,
                        "total_amount": invoice.grand_total, "outstanding_amount": invoice.outstanding_amount, "allocated_amount": flt(doc.amount)}] if invoice else []})
    entry.update({"owner": user, "modified_by": user, "creation": now(), "modified": now()})
    entry.flags.keep_user_and_timestamp = True  # the books name the person who paid, not the server
    return entry
