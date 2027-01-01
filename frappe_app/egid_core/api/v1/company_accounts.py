"""Our own bank accounts: finance asks, a verification officer checks the bank's paper, the owner decides, and the server alone writes to ERPNext.

New data never overwrites an account. A new one opens and the old one closes, so what was paid through the old one keeps saying so.
"""
import frappe
from frappe import _
from frappe.model.rename_doc import get_link_fields
from frappe.utils import now_datetime

from egid_core.api.v1.contracting import _decision, _different, _load, _reason
from egid_core.api.v1.master_data import _save, _wait_for
from egid_core.egid_finance.doctype.egid_company_bank_change.egid_company_bank_change import WRITTEN
from egid_core.master_data import FLAG, our_state
from egid_core.security import require_finance_operator, require_owner_approver, require_verification_officer
from egid_core.workflow_flags import preserve_workflow_flags

CHANGE = "EGID Company Bank Change"
OLD = {"old_account": "name", "old_bank": "bank", "old_iban": "iban", "old_account_no": "bank_account_no", "old_branch_code": "branch_code", "old_ledger": "account",
       "old_is_default": "is_default", "old_disabled": "disabled"}
KEPT = ("bank", "iban", "account_no", "branch_code", "currency", "ledger")


def _present(doc):
    """What the account says now, read under a lock, and which account is the default one."""
    account = doc.bank_account and frappe.db.get_value("Bank Account", doc.bank_account, list(OLD.values()), as_dict=True, for_update=True) or {}
    values = {field: account.get(source) or None for field, source in OLD.items()}
    values["old_currency"] = _currency(account["account"], doc.company) if account.get("account") else None
    values["old_default_account"] = frappe.db.get_value("Bank Account", {"company": doc.company, "is_company_account": 1, "is_default": 1, "disabled": 0}, "name", for_update=True)
    return values


def _currency(ledger, company):
    return frappe.db.get_value("Account", ledger, "account_currency") or frappe.db.get_value("Company", company, "default_currency")


@frappe.whitelist(methods=["POST"])
def submit_company_bank_change(name):
    user = require_finance_operator("company_bank_change_submit")
    _wait_for("Company", CHANGE, "company", name)  # two requests of one company are compared one after the other
    doc = _load(CHANGE, name, "Draft")
    doc.check()
    now = _present(doc)
    _still_possible(doc, now)
    for same in ({"bank_account": doc.bank_account}, {"new_iban": doc.new_iban}, {"use_ledger": doc.use_ledger}):
        waiting = all(same.values()) and frappe.db.get_value(CHANGE, {**same, "status": ["like", "Awaiting%"], "name": ["!=", doc.name]}, for_update=True)
        if waiting:
            frappe.throw(_("Another change for this bank account is waiting: {0}.").format(waiting))
    if doc.change_type not in WRITTEN:  # the owner approves the account as it stands, so the record says what that was
        now.update({"new_" + field: now["old_" + field] for field in KEPT})
    elif now["old_is_default"]:
        now["new_is_default"] = 1
    return _save(doc, status="Awaiting Review", submitted_by=user, submitted_on=now_datetime(), **now)


def _still_possible(doc, now):
    if doc.change_type == "Change Account" and not any((doc.get("new_" + field) or None) != now["old_" + field] for field in ("bank", "iban", "account_no", "branch_code", "currency")) \
            and not doc.use_ledger:
        frappe.throw(_("Nothing changes. Write the new data."))
    if doc.change_type == "Confirm Account" and _state(doc.bank_account) == "Approved":
        frappe.throw(_("This bank account is approved already."))
    if doc.change_type in ("Confirm Account", "Enable Again") and now["old_iban"] and frappe.db.exists(
            "Bank Account", {"iban": now["old_iban"], "disabled": 0, "name": ["!=", doc.bank_account]}):
        frappe.throw(_("Another open bank account has this IBAN."))
    if doc.change_type == "Make Default":
        if _state(doc.bank_account) != "Approved":
            frappe.throw(_("Only an approved bank account can become the default one."))
        if now["old_is_default"]:
            frappe.throw(_("This is the default bank account already."))
    if doc.change_type == "Delete" and _used(doc.bank_account, now["old_ledger"]):
        frappe.throw(_("This bank account was used, so it stays on file. Ask to disable it."))


def _state(account):
    return our_state(frappe.db.get_value("Bank Account", account, "*", as_dict=True))


def _used(account, ledger):
    """Any record that names the account, or any entry in its ledger, also a cancelled one. Locking reads: a payment that was stored
    while this request waited for the account is newer than the start of this transaction."""
    named = [("GL Entry", "account", ledger)] if ledger else []
    named += [(link.parent, link.fieldname, account) for link in get_link_fields("Bank Account") if not link.issingle and link.parent != CHANGE]
    return any(frappe.db.get_value(doctype, {field: value}, "name", for_update=True) for doctype, field, value in named)


@frappe.whitelist(methods=["POST"])
def review_company_bank_change(name, decision, note):
    user = require_verification_officer("company_bank_change_review")
    doc = _load(CHANGE, name, "Awaiting Review")
    _different(user, doc.owner, doc.submitted_by)
    return _save(doc, status="Awaiting Owner" if _decision(decision, "Approved", "Rejected") == "Approved" else "Rejected",
                 reviewed_by=user, reviewed_on=now_datetime(), review_note=_reason(note))


@frappe.whitelist(methods=["POST"])
def decide_company_bank_change(name, decision, note):
    user = require_owner_approver("company_bank_change_decision")
    _wait_for("Company", CHANGE, "company", name)
    doc = _load(CHANGE, name, "Awaiting Owner")
    _different(user, doc.owner, doc.submitted_by, doc.reviewed_by)
    values = {"decided_by": user, "decided_on": now_datetime(), "decision_note": _reason(note)}
    if _decision(decision, "Approved", "Rejected") == "Rejected":
        return _save(doc, status="Rejected", **values)
    now = _present(doc)
    if any((doc.get(field) or None) != value for field, value in now.items()):
        frappe.throw(_("The bank account changed after this request. Reject it and write a new one."))
    if doc.change_type in WRITTEN:
        doc.check()
    _still_possible(doc, now)
    with preserve_workflow_flags(FLAG):
        answer = _save(doc, status="Applied", **_apply(doc), **values)
        if doc.change_type == "Delete":  # last, so that the record of it is stored with the name still valid
            frappe.delete_doc("Bank Account", doc.bank_account, ignore_permissions=True, force=True)
    return answer


def _apply(doc):
    if doc.change_type in WRITTEN:
        if doc.change_type == "Change Account":
            _write(doc.bank_account, disabled=1, is_default=0)
        if doc.new_is_default:
            _no_default(doc)
        ledger = doc.use_ledger or _open_ledger(doc)
        account = frappe.get_doc({
            "doctype": "Bank Account", "account_name": f"{doc.new_account_name.strip()} {doc.name}", "bank": doc.new_bank, "is_company_account": 1, "company": doc.company,
            "account": ledger, "iban": doc.new_iban, "bank_account_no": doc.new_account_no, "branch_code": doc.new_branch_code, "is_default": doc.new_is_default,
        }).insert(ignore_permissions=True)
        return {"applied_account": account.name, "new_ledger": ledger}
    if doc.change_type == "Make Default":
        _no_default(doc)
        _write(doc.bank_account, is_default=1)
    elif doc.change_type == "Disable":
        _write(doc.bank_account, disabled=1, is_default=0)
    elif doc.change_type == "Enable Again":
        _write(doc.bank_account, disabled=0)
    return {"applied_account": doc.bank_account}


def _write(name, **values):
    account = frappe.get_doc("Bank Account", name)
    account.update(values)
    account.save(ignore_permissions=True)


def _no_default(doc):
    if doc.old_default_account and frappe.db.get_value("Bank Account", doc.old_default_account, "is_default"):
        _write(doc.old_default_account, is_default=0)


def _open_ledger(doc):
    """ERPNext keeps one ledger for each bank account. The old ledger keeps the old entries; its balance moves only by a transfer that somebody books."""
    group = doc.old_ledger and frappe.db.get_value("Account", doc.old_ledger, "parent_account")
    group = group or frappe.db.get_value("Account", {"company": doc.company, "account_type": "Bank", "is_group": 1, "disabled": 0}, "name")
    if not group:
        frappe.throw(_("This company has no group for bank ledgers. Choose an existing ledger."))
    return frappe.get_doc({"doctype": "Account", "account_name": f"{doc.new_account_name.strip()} {doc.name}", "company": doc.company, "parent_account": group,
                           "account_type": "Bank", "account_currency": doc.new_currency}).insert(ignore_permissions=True).name


def free_ledger_rows(company):
    used = frappe.get_all("Bank Account", {"account": ["is", "set"]}, pluck="account", limit=0)
    rows = frappe.get_all("Account", {"company": company, "account_type": "Bank", "is_group": 0, "disabled": 0, "name": ["not in", used or [""]]}, ["name", "account_currency"], limit=0)
    for row in rows:
        row.account_currency = row.account_currency or frappe.db.get_value("Company", company, "default_currency")
    return rows


@frappe.whitelist(methods=["GET"])
def free_ledgers(company):
    """Names only, and only of bank ledgers that no bank account uses. Finance has no right on the chart of accounts and gets none for this."""
    require_finance_operator("company_bank_change_submit")
    return [row.name for row in free_ledger_rows(str(company or ""))]
