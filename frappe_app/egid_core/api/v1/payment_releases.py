"""Money for anybody but a supplier: an accountant drafts the entry, finance asks, a second officer checks, the owner decides, and only the server submits it.

What was approved is the document itself. Its receiver, ledgers and amounts are sealed when finance asks, and compared again at every step.
"""
import hashlib
from contextlib import contextmanager

import frappe
from frappe import _
from frappe.utils import fmt_money, flt, now_datetime

from egid_core.api.v1.contracting import _decision, _different, _load, _reason
from egid_core.api.v1.master_data import _save, _wait_for
from egid_core.master_data import RELEASING, _guard_our_accounts, _money_ledgers, _moves, _substance
from egid_core.security import record_refusal, require_finance_operator, require_owner_approver
from egid_core.workflow_flags import preserve_workflow_flags

RELEASE = "EGID Payment Release"
LIVE = ("Awaiting Review", "Awaiting Owner", "Approved")


@frappe.whitelist(methods=["POST"])
def submit_payment_release(name):
    user = require_finance_operator("payment_release_submit")
    _wait_for("Company", RELEASE, "company", name)  # two requests for one paper are compared one after the other
    doc = _load(RELEASE, name, "Draft")
    voucher = _voucher(doc)
    doc.check(voucher)
    _guard_our_accounts(voucher)
    for same, states in (({"voucher_type": doc.voucher_type, "voucher_no": doc.voucher_no}, LIVE), ({"company": doc.company, "evidence_reference": doc.evidence_reference}, (*LIVE, "Paid"))):
        other = frappe.db.get_value(RELEASE, {**same, "status": ["in", states], "name": ["!=", doc.name]}, for_update=True)
        if other:
            frappe.throw(_("There is already a payment for the same paper: {0}.").format(other))
    return _save(doc, status="Awaiting Review", submitted_by=user, submitted_on=now_datetime(), seal=_seal(voucher), **_shown(voucher))


@frappe.whitelist(methods=["POST"])
def review_payment_release(name, decision, note):
    user = require_finance_operator("payment_release_review")
    doc = _load(RELEASE, name, "Awaiting Review")
    voucher = _voucher(doc)
    _different(user, doc.owner, doc.submitted_by, voucher.owner, voucher.modified_by)
    approved = _decision(decision, "Approved", "Rejected") == "Approved"
    if approved:
        _unchanged(doc, voucher)
    return _save(doc, status="Awaiting Owner" if approved else "Rejected", reviewed_by=user, reviewed_on=now_datetime(), review_note=_reason(note))


@frappe.whitelist(methods=["POST"])
def decide_payment_release(name, decision, note):
    user = require_owner_approver("payment_release_decision")
    doc = _load(RELEASE, name, "Awaiting Owner")
    voucher = _voucher(doc)
    _different(user, doc.owner, doc.submitted_by, doc.reviewed_by, voucher.owner, voucher.modified_by)
    if _decision(decision, "Approved", "Rejected") == "Approved":
        _unchanged(doc, voucher)
    return _save(doc, status=decision, decided_by=user, decided_on=now_datetime(), decision_note=_reason(note))


@frappe.whitelist(methods=["POST"])
def withdraw_payment_release(name, note):
    user = require_finance_operator("payment_release_withdraw")
    return _save(_load(RELEASE, name, *LIVE), status="Withdrawn", closed_by=user, closing_note=_reason(note))


@frappe.whitelist(methods=["POST"])
def pay_release(name):
    """Submits the approved document, once. Asked again, it answers with what is already booked."""
    user = require_finance_operator("payment_release_execute")
    doc = _load(RELEASE, name, "Approved", "Paid")
    if doc.status == "Paid":
        return {"name": doc.name, "status": doc.status, "voucher_no": doc.voucher_no, "already_paid": True}
    voucher = _voucher(doc)
    doc.check(voucher)  # the receiver may have become a supplier since
    _unchanged(doc, voucher)
    with _server_submits(voucher):
        voucher.submit()
    if _seal(voucher) != doc.seal:  # ERPNext fills in fields while it submits. Nothing that was approved may be among them
        _refuse_change(doc)
    voucher.db_set("modified_by", user, update_modified=False)  # the books name the person who paid, not the server
    return {**_save(doc, status="Paid", paid_by=user, paid_on=now_datetime()), "voucher_no": doc.voucher_no}


@frappe.whitelist(methods=["POST"])
def reverse_payment_release(name, note):
    """A wrong booking is cancelled only by the owner's decision. ERPNext keeps both the entry and its reversal."""
    user = require_owner_approver("payment_release_reverse")
    doc = _load(RELEASE, name, "Paid")
    note = _reason(note)
    voucher = _voucher(doc)
    with _server_submits(voucher):
        voucher.cancel()
    return _save(doc, status="Reversed", closed_by=user, closing_note=note)


def _voucher(doc):
    if doc.voucher_type not in ("Journal Entry", "Payment Entry") or not frappe.db.exists(doc.voucher_type, doc.voucher_no):
        frappe.throw(_("The document of this release does not exist any more. Withdraw the release."))
    return frappe.get_doc(doc.voucher_type, doc.voucher_no, for_update=True)


def _seal(voucher):
    header, amounts, rows = _substance(voucher)
    return hashlib.sha256(frappe.as_json([voucher.doctype, voucher.name, header, amounts, sorted([list(key) if isinstance(key, tuple) else [key], amount] for key, amount in rows.items())]).encode()).hexdigest()


def _unchanged(doc, voucher):
    if voucher.docstatus != 0 or _seal(voucher) != doc.seal:
        _refuse_change(doc)


def _refuse_change(doc):
    record_refusal("payment_release", "the payment document changed after the request", doc)
    frappe.throw(_("The payment document changed after this request. Withdraw it and write a new one."), frappe.PermissionError)


def _shown(voucher):
    """What the reviewer and the owner read before they decide. It comes from the document, not from whoever asks."""
    moves = _moves(voucher)
    money = _money_ledgers([ledger for ledger, _leaves, _name in moves])
    if voucher.doctype == "Payment Entry":
        rows = [(voucher.paid_from, "", -flt(voucher.paid_amount)), (voucher.paid_to, voucher.party_name or "", flt(voucher.received_amount))]
        rows += [(row.account, "", flt(row.amount)) for row in voucher.get("deductions") or []]
    else:
        rows = [(row.account, row.party or "", flt(row.debit_in_account_currency) - flt(row.credit_in_account_currency)) for row in voucher.accounts]
    currency = next(frappe.db.get_value("Account", ledger, "account_currency") for ledger, leaves, _name in moves if leaves and ledger in money)
    lines = [f"{'+' if amount > 0 else '−'} {fmt_money(abs(amount), currency=frappe.db.get_value('Account', account, 'account_currency'))} · {account}" + (f" · {party}" if party else "")
             for account, party, amount in rows if amount]
    return {"amount": sum(-amount for account, _party, amount in rows if account in money and amount < 0), "currency": currency, "content": "\n".join(lines)}


@contextmanager
def _server_submits(voucher):
    """This one document, for these lines only. ERPNext asks for rights on the ledgers that nobody in the approval needs."""
    person = frappe.session.user
    with preserve_workflow_flags(RELEASING, values={RELEASING: (voucher.doctype, voucher.name)}):
        frappe.session.user = "Administrator"
        try:
            yield
        finally:
            frappe.session.user = person
