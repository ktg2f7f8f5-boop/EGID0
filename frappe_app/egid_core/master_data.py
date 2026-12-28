"""ERPNext customers, the bank and tax data of suppliers, and our own bank accounts change only through their approved EGID record.

The guards run on every save, whoever makes it and from wherever: a form, the API, an import, or another app.
"""
import frappe
from frappe import _
from frappe.utils import cint, cstr, flt

from egid_core.database_setting import require_safe_database
from egid_core.money_seats import require_seat
from egid_core.security import recorded

FLAG = "egid_master_data_action"
PAYING = "egid_supplier_payment_action"
RELEASING = "egid_payment_release_action"  # holds the one document that the server submits or reverses  # set by the server while it books an approved payment
BANK_IDENTITY = ("account_name", "bank", "iban", "bank_account_no", "branch_code", "party_type", "party", "is_company_account", "is_default", "disabled")

PAYEE = ("bank", "iban", "bank_account_no", "branch_code")
OURS = (*BANK_IDENTITY, "company", "account")
LEDGER = ("account_currency", "account_type", "company", "is_group")
MONEY = ("Bank", "Cash")
SAYS = ("company", "posting_date", "voucher_type", "payment_type", "mode_of_payment", "party_type", "party", "party_name", "pay_to_recd_from", "bank_account", "party_bank_account",
        "paid_from", "paid_to", "reference_no", "cheque_no")


def _approved():
    return bool(frappe.flags.get(FLAG))


@recorded
def guard_customer(doc, method=None):
    if not _approved():
        frappe.throw(_("An ERPNext customer is created only from an approved EGID Customer Request."), frappe.PermissionError)


@recorded
def guard_supplier(doc, method=None):
    before = doc.get_doc_before_save()
    if not _approved() and (doc.tax_id or "") != ((before and before.tax_id) or ""):
        _refuse()


@recorded
def guard_bank_account(doc, method=None):
    before = doc.get_doc_before_save()
    if _approved():
        return
    changed = lambda fields: before is None or any((doc.get(field) or "") != (before.get(field) or "") for field in fields)
    if (cint(doc.is_company_account) or (before and before.is_company_account)) and changed(OURS):
        _refuse_ours()
    if "Supplier" in (doc.party_type, before and before.party_type) and changed(BANK_IDENTITY):
        _refuse()


@recorded
def guard_bank_account_delete(doc, method=None):
    if _approved():
        return
    if doc.is_company_account:
        _refuse_ours()
    if doc.party_type == "Supplier":
        _refuse()


@recorded
def guard_merge(doc, method=None, old=None, new=None, merge=False):
    """Joining two records moves the bank accounts of one to the other. A new name for one of ours would also stand on every old payment."""
    pair = [doc, frappe.db.get_value("Bank Account", new, ["party_type", "is_company_account"], as_dict=True)] if doc.doctype == "Bank Account" else []
    if any(row and row.is_company_account for row in pair):
        _refuse_ours()
    if merge and (not pair or any(row and row.party_type == "Supplier" for row in pair)):
        frappe.throw(_("These records cannot be merged."), frappe.PermissionError)


@recorded
def guard_bank(doc, method=None, old=None, new=None, merge=False):
    """Bank, before_rename: the name of a bank is part of what was approved."""
    if frappe.db.exists("Bank Account", {"bank": ["in", [doc.name, new]], "is_company_account": 1}) or frappe.db.exists("Bank Account", {"bank": ["in", [doc.name, new]], "party_type": "Supplier"}):
        frappe.throw(_("Approved bank accounts name this bank, so its name stays."), frappe.PermissionError)


@recorded
def guard_ledger(doc, method=None):
    """Account, validate: the currency and kind of the ledger behind one of our bank accounts are part of what was approved."""
    before = doc.get_doc_before_save()
    if not before or _approved() or not any((doc.get(field) or "") != (before.get(field) or "") for field in LEDGER):
        return
    if _account_of(doc.name):
        _refuse_ours()
    if before.account_type in MONEY and frappe.db.exists("GL Entry", {"account": doc.name}):
        frappe.throw(_("This ledger already holds entries of a bank or cash account, so its kind stays."), frappe.PermissionError)


@recorded
def guard_ledger_merge(doc, method=None, old=None, new=None, merge=False):
    """Account, before_rename: joining two ledgers rewrites the entries of one."""
    if merge and (_account_of(doc.name) or _account_of(new)):
        _refuse_ours()


@recorded
def guard_company_merge(doc, method=None, old=None, new=None, merge=False):
    """Company, before_rename: joining two companies would carry the approvals and the books of one over to the other."""
    if merge:
        frappe.throw(_("The books of a company are never deleted or joined with another company's."), frappe.PermissionError)


@recorded
def guard_books_wipe(doc, method=None):
    """ERPNext's Transaction Deletion Record deletes the ledger, the bank accounts and their approvals past every check of a record."""
    frappe.throw(_("The books of a company are never deleted or joined with another company's."), frappe.PermissionError)


def _account_of(ledger):
    return frappe.db.get_value("Bank Account", {"account": ledger, "is_company_account": 1}, "name")


def our_state(account):
    """The last applied EGID Company Bank Change about this account decides, if the account still says what was approved."""
    change = frappe.db.sql("""select change_type, applied_account, company, new_bank, new_iban, new_account_no, new_branch_code, new_ledger, new_currency
        from `tabEGID Company Bank Change` where status = 'Applied' and %(name)s in (applied_account, bank_account)
        order by decided_on desc, name desc limit 1""", {"name": account.name}, as_dict=True)
    if not change:
        return "Never Approved"
    change = change[0]
    closed = change.change_type in ("Disable", "Delete") or change.applied_account != account.name
    currency = frappe.db.get_value("Account", account.account, "account_currency") or frappe.db.get_value("Company", account.company, "default_currency")
    same = (change.new_bank or "", change.new_iban or "", change.new_account_no or "", change.new_branch_code or "", change.new_ledger, change.new_currency, change.company) == (
        account.bank or "", account.iban or "", account.bank_account_no or "", account.branch_code or "", account.account, currency, account.company)
    if closed != bool(account.disabled) or not account.is_company_account or not (same or closed):
        return "Changed After Approval"
    return "Closed" if closed else "Approved"


def _locked(name):
    """The account as it is now, held until this payment is stored. A change of it comes wholly before or wholly after."""
    row = frappe.db.sql("select * from `tabBank Account` where name = %s lock in share mode", name, as_dict=True)
    return row[0] if row else None


def ledger_state(ledger):
    """None for a ledger that is not a bank's. A bank ledger without one of our approved accounts moves no money."""
    name = ledger and _account_of(ledger)
    if name:
        account = _locked(name)
        return our_state(account) if account and account.account == ledger else "Changed After Approval"
    return "No Bank Account" if ledger and frappe.db.get_value("Account", ledger, "account_type") == "Bank" else None


def require_our_account(name):
    account = _locked(name)
    if not account or not account.is_company_account or our_state(account) != "Approved":
        _unapproved()


def _moves(doc):
    """The ledgers that a payment document moves money on: ledger, whether money leaves it, and the bank account that the document names for it."""
    if doc.doctype == "Payment Entry":
        moves = [(doc.paid_from, True, doc.bank_account)] if doc.payment_type != "Receive" else []
        return moves + ([(doc.paid_to, False, None if moves else doc.bank_account)] if doc.payment_type != "Pay" else [])
    if doc.doctype == "Journal Entry":
        ours = lambda name: name if name and frappe.db.get_value("Bank Account", name, "is_company_account") else None
        return [(row.account, flt(row.debit_in_account_currency) < flt(row.credit_in_account_currency), ours(row.bank_account)) for row in doc.accounts]
    return []


def _guard_our_accounts(doc):
    """Money in or out, in the documents that move it or announce it."""
    if doc.doctype == "Payment Order":
        require_our_account(doc.company_bank_account)
    if doc.doctype == "Payment Request" and doc.bank_account and frappe.db.get_value("Bank Account", doc.bank_account, "is_company_account"):
        require_our_account(doc.bank_account)
    moves = _moves(doc)
    states = [(ledger_state(ledger), leaves) for ledger, leaves, _name in moves]
    # A closed account may still hold money. It leaves only for approved accounts of ours, and nothing comes in.
    emptied = all(state == "Approved" or (state == "Closed" and leaves) for state, leaves in states) and any(not leaves for _state, leaves in states)
    if not emptied and any(state not in (None, "Approved") for state, _leaves in states):
        _unapproved()
    for (state, _leaves), (ledger, _out, name) in zip(states, moves, strict=True):
        if name and not (emptied and state == "Closed" and name == _account_of(ledger)):
            require_our_account(name)


@recorded
def guard_ledger_entry(doc, method=None):
    """GL Entry, validate: the last gate. Whatever document writes to a bank ledger passes here, also one that the guards above do not know."""
    if doc.is_cancelled or doc.flags.from_reversal:
        return
    leaves = flt(doc.credit_in_account_currency) > flt(doc.debit_in_account_currency)
    if leaves and not doc.flags.from_repost and frappe.db.get_value("Account", doc.account, "account_type") in MONEY and not _says_so(doc):
        frappe.throw(_("Money leaves our accounts only with a payment entry or a journal entry that names the account. A sale is refunded with a payment entry."), frappe.PermissionError)
    state = ledger_state(doc.account)
    if state in (None, "Approved") or (state == "Closed" and (doc.flags.from_repost or leaves)):
        return
    _unapproved()


def _says_so(entry):
    """The document behind the entry says itself that money leaves this ledger. It was checked when it was submitted."""
    if entry.voucher_type not in ("Payment Entry", "Journal Entry"):
        return False
    return any(leaves and ledger == entry.account for ledger, leaves, _name in _moves(frappe.get_doc(entry.voucher_type, entry.voucher_no)))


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


def approved_account(supplier):
    """The one open account of the supplier, locked, if it was approved and still says what was approved."""
    name = frappe.db.get_value("Bank Account", {"party_type": "Supplier", "party": supplier, "disabled": 0}, order_by="is_default desc, creation desc", for_update=True)
    _check_payee(supplier, name)
    return frappe.db.get_value("Bank Account", name, ["name", *PAYEE], as_dict=True)


@recorded
def guard_payment(doc, method=None):
    """Money goes to a supplier only through an approved EGID Supplier Payment, and moves only through approved accounts of ours.
    Runs on every save, on submitting, and on a change after it."""
    require_safe_database()
    if method == "before_update_after_submit" and doc.doctype in ("Payment Entry", "Journal Entry"):
        # What is booked keeps its receiver, ledgers and amounts. Matching it with invoices changes none of them.
        if _substance(doc, "title") != _substance(doc.get_doc_before_save(), "title"):
            frappe.throw(_("This payment is booked. Its receiver, accounts and amounts stay as they were approved."), frappe.PermissionError)
        return
    if method != "before_update_after_submit":  # its account may have closed since
        _guard_our_accounts(doc)
    if doc.doctype == "Purchase Invoice":
        if doc.is_paid and not doc.is_return:
            _only_by_request()
    elif doc.doctype == "Payment Order":
        for row in doc.references:
            _check_payee(row.supplier, row.bank_account)
    elif doc.doctype == "Journal Entry":
        _guard_journal(doc, method)
    elif doc.doctype == "Payment Request":
        if doc.party_type == "Supplier":
            _check_payee(doc.party, doc.bank_account)
            _show_payee(doc)
    elif doc.payment_type == "Pay" and doc.party_type == "Supplier":
        if not frappe.flags.get(PAYING):
            _only_by_request()
        _check_payee(doc.party, doc.party_bank_account)
    else:
        if doc.party_type == "Supplier" and doc.party_bank_account:
            _check_payee(doc.party, doc.party_bank_account)
        if doc.payment_type != "Receive":
            _released(doc, method)


def _substance(doc, *more):
    """Everything in a payment document that decides who receives how much from where."""
    if not doc:
        return None
    rows = {}
    for row in doc.get("accounts") or []:
        key = (row.account, row.party_type or "", row.party or "", row.bank_account or "")
        rows[key] = flt(rows.get(key, 0) + flt(row.debit_in_account_currency) - flt(row.credit_in_account_currency), 6)
    for row in doc.get("deductions") or []:
        rows[row.account] = flt(rows.get(row.account, 0) + flt(row.amount), 6)
    amounts = [flt(doc.get(field), 6) for field in ("paid_amount", "received_amount", "source_exchange_rate", "target_exchange_rate")]
    return [cstr(doc.get(field)) for field in (*SAYS, *more)], amounts, {key: amount for key, amount in rows.items() if amount}


@recorded
def guard_payment_cancel(doc, method=None):
    """before_cancel: what a request has booked is reversed only through that request, and nobody hides an own booking of money."""
    require_safe_database()
    if frappe.flags.get(RELEASING) == (doc.doctype, doc.name):
        return
    if frappe.db.exists("EGID Payment Release", {"voucher_type": doc.doctype, "voucher_no": doc.name, "status": "Paid"}):
        frappe.throw(_("Only the owner can reverse this payment, in its EGID Payment Release."), frappe.PermissionError)
    entries = frappe.get_all("GL Entry", {"voucher_type": doc.doctype, "voucher_no": doc.name}, ["owner", "account"])  # a sale has its cash in the ledger, not in fields of its own
    if frappe.session.user in {entry.owner for entry in entries} and not frappe.flags.get(PAYING) and _money_ledgers([entry.account for entry in entries]):
        frappe.throw(_("Somebody other than the person who booked this money has to cancel it."), frappe.PermissionError)
    if doc.doctype == "Payment Entry" and doc.payment_type == "Pay" and doc.party_type == "Supplier" and not frappe.flags.get(PAYING) and frappe.db.exists("EGID Supplier Payment", {"payment_entry": doc.name}):
        frappe.throw(_("Only the owner can reverse this payment, in its EGID Supplier Payment."), frappe.PermissionError)


def _guard_journal(doc, method):
    """Money leaves when a bank or cash account is credited. Never to a supplier in a journal entry; to others only with a second person."""
    amounts = [flt(row.debit_in_account_currency) - flt(row.credit_in_account_currency) for row in doc.accounts]
    money = _money_ledgers([row.account for row in doc.accounts])
    owed_less = {}
    leaves = any(row.account in money and amount < 0 for row, amount in zip(doc.accounts, amounts, strict=True))
    for row, amount in zip(doc.accounts, amounts, strict=True):
        if row.party_type != "Supplier":
            if row.bank_account and not frappe.db.get_value("Bank Account", row.bank_account, "is_company_account"):
                frappe.throw(_("This bank account is not an approved account of this supplier."), frappe.PermissionError)
            continue
        owed_less[row.party] = owed_less.get(row.party, 0) + amount
        if leaves and amount > 0:
            _only_by_request()
        if row.bank_account:
            _check_payee(row.party, row.bank_account)
    if leaves:
        _released(doc, method)
    elif any(flt(amount, 6) > 0 for amount in owed_less.values()):
        _second_person(doc, method, _("A supplier is owed less after this entry, so somebody other than its writer has to submit it."))


def needs_release(doc):
    """Money leaves our accounts, and not only for another approved bank account of ours. Suppliers have their own request."""
    if doc.doctype == "Payment Entry" and doc.payment_type == "Pay" and doc.party_type == "Supplier":
        return False
    moves = _moves(doc)
    money = _money_ledgers([ledger for ledger, _leaves, _name in moves])
    if not any(leaves and ledger in money for ledger, leaves, _name in moves):
        return False
    if doc.get("payment_type") == "Pay" or doc.get("deductions"):  # a loss written beside a transfer is money that somebody receives
        return True
    return not all((ledger in money) if leaves else ledger_state(ledger) == "Approved" for ledger, leaves, _name in moves)


def _released(doc, method):
    """The owner approved exactly this document and the server submits it. Between our own accounts a second person is enough."""
    if method != "on_submit" or frappe.flags.get(RELEASING) == (doc.doctype, doc.name):
        return
    if needs_release(doc):
        frappe.throw(_("Money leaves our accounts with this entry. It is submitted only through an EGID Payment Release that the owner approved."), frappe.PermissionError)
    _second_person(doc, method)


def _money_ledgers(names):
    return set(frappe.get_all("Account", {"name": ["in", names or [""]], "account_type": ["in", MONEY]}, pluck="name"))


def _second_person(doc, method, why=None):
    """Whoever changes the contents in the call that submits is its writer. A program that submits by itself (Auto Repeat, as Administrator) is no second person."""
    if method != "on_submit":
        return
    before = doc.get_doc_before_save()
    if not before or frappe.session.user in (doc.owner, before.modified_by, "Administrator") or _substance(before) != _substance(doc):
        frappe.throw(why or _("Money leaves our accounts with this entry, so somebody other than its writer has to submit it."), frappe.PermissionError)
    require_seat("ledger_submit")


def _only_by_request():
    frappe.throw(_("Pay a supplier through an EGID Supplier Payment. The server writes the payment entry after its approval."), frappe.PermissionError)


def _unapproved():
    frappe.throw(_("Money moves only through a bank account of ours that the owner approved. See EGID Company Bank Change."), frappe.PermissionError)


def _refuse_ours():
    frappe.throw(_("Our own bank accounts change only through an approved EGID Company Bank Change."), frappe.PermissionError)


def _refuse():
    frappe.throw(_("The bank and tax data of a supplier change only through an approved EGID Supplier Change."), frappe.PermissionError)
