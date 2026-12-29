"""Who may approve or pay money: a role is not enough, the owner has to know that the account is in the hands of its own person.

An administrator of accounts can set a password, give a role, rename an account or act as somebody else. So the right to move money hangs on a seat.
The holder asks for it with a new password of their own and gets a code. They tell the owner the code, by phone or face to face, and the owner confirms.
The seat holds a fingerprint of the account. A password, key, role, address or name that changes afterwards breaks it, however it was changed.
"""
import hashlib
import hmac
import secrets

import frappe
from frappe import _
from frappe.utils import now_datetime

from egid_core import owner_identity
from egid_core.database_setting import require_safe_database
from egid_core.owner_identity import REPLACED

SEAT = "EGID Money Seat"
ROLES = ("EGID Owner", "EGID Finance Officer", "EGID Verification Officer", "EGID Brokerage Officer", "EGID Read Only Auditor", "Accounts User", "Accounts Manager", "Auditor")
# Actions of finance and verification that belong to money. The owner needs the seat for every decision.
STEPS = ("supplier_change_", "supplier_payment_", "company_bank_change_", "payment_release_", "money_", "brokerage_", "consultation_", "service_request_")
# What a broker does that binds the company. Without it, whoever makes accounts could be the broker and the approver of a mandate at once.
BROKER_STEPS = ("brokerage_mandate_submission", "brokerage_mandate_return", "brokerage_offer_workflow", "brokerage_deal_completion", "brokerage_deal_return")
MARK = "egid_signed_in_with_password"
WRONG_CODES = 5


def _keyed(*parts):
    """The key lives in the site configuration, so the database alone cannot produce a matching value."""
    from frappe.utils.password import get_encryption_key

    return hmac.new(get_encryption_key().encode(), frappe.as_json(parts, indent=None).encode(), hashlib.sha256).hexdigest()


def held_roles(account):
    """What stands in the account. For an owner that is not yet what it is worth, see owner_identity."""
    from frappe.permissions import get_roles

    return getattr(get_roles, "egid", get_roles)(account)


def money_roles(account):
    return sorted(set(held_roles(account)).intersection(ROLES))


def fingerprint(account):
    """Read from the tables, because a password is also changed without saving the user record."""
    person = frappe.db.sql("select name, email, enabled, api_key from tabUser where name = %s", account)
    held = frappe.db.sql("select fieldname, password from `__Auth` where doctype = 'User' and name = %s and fieldname in ('password', 'api_secret') order by fieldname", account)
    return _keyed([list(row) for row in person], [list(row) for row in held], money_roles(account))


def confirmed(account):
    """The account is as it was when somebody confirmed it, and the signature of that confirmation is right."""
    found = frappe.get_all(SEAT, {"account": account, "status": "Confirmed", "seal": fingerprint(account)}, ["name", "account", "status", "roles", "seal", "decided_by", "decided_on", "generation", "binding"], limit=0)
    return any(owner_identity.bound(seat) for seat in found)


def signed_in_with_password():
    current = getattr(frappe.local, "session_obj", None)
    return bool(current and current.data.data.get(MARK))


def mark_session():
    """This session was opened with the account's own password. Not one opened by acting as somebody, by a link or by another service."""
    frappe.local.session_obj.data.data[MARK] = 1
    frappe.local.session_obj.update(force=True)
    owner_identity.forget()
    frappe.cache.hdel("bootinfo", frappe.session.user)  # what the Desk remembers may come from a session without the password


def after_sign_in(login_manager=None):
    """on_session_creation. The same condition by which Frappe itself decides to check a password."""
    request = getattr(frappe.local, "request", None)
    if request and frappe.session.user != "Guest" and (frappe.form_dict.get("cmd") == "login" or request.path == "/api/method/login"):
        mark_session()


def require_seat(action):
    """Called for each step of a payment. Whoever works in the server console holds the site anyway and is outside this rule."""
    require_safe_database(action)
    request = getattr(frappe.local, "request", None)
    if not request and not getattr(frappe.local, "job", None):
        return
    why = None
    if request and frappe.get_request_header("Authorization"):
        key = getattr(getattr(frappe.local, "egid_access", None), "key", None)
        why = None if key and not key.get("token") else "not with a key of the account itself"
    elif request and not signed_in_with_password():
        why = "this session was not opened with the password of the account"
    why = why or (None if confirmed(frappe.session.user) else "the account has no confirmed seat, or it changed since")
    if why:
        from egid_core.security import record_refusal

        record_refusal("money_seat", f"{action}: {why}")
        frappe.throw(_("Your account is not confirmed for money, or its password, key or roles changed since. Sign in with your password and ask for the confirmation from your user page."), frappe.PermissionError)


def store(account, status, **values):
    """Closes what the account had before and writes the new seat."""
    from egid_core.workflow_flags import preserve_workflow_flags

    require_safe_database("money_seat")
    if not frappe.db.get_value("User", account, "name", for_update=True) or not money_roles(account):
        frappe.throw(_("This account has no role that approves, pays or reads money."))
    if owner_identity.OWNER in money_roles(account) and account != owner_identity.owner():
        frappe.throw(_("There is one owner, and only whoever holds the server names another one."), frappe.PermissionError)
    with preserve_workflow_flags("egid_contracting_action"):
        for name in frappe.get_all(SEAT, {"account": account, "status": ["in", ["Awaiting Owner", "Confirmed"]]}, pluck="name"):
            old = frappe.get_doc(SEAT, name)
            old.update({"status": "Closed", "closed_by": frappe.session.user, "closing_note": REPLACED, "binding": None})
            old.save(ignore_permissions=True)
        person = frappe.db.get_value("User", account, ["full_name", "email", "api_key"], as_dict=True)
        seat = frappe.get_doc({"doctype": SEAT, "account": account, "status": status, "holder_name": person.full_name, "email": person.email, "has_key": int(bool(person.api_key)),
                               "roles": ", ".join(money_roles(account)), "asked_on": now_datetime(), "seal": fingerprint(account), **values}).insert(ignore_permissions=True)
    if status == "Confirmed":
        seat.db_set(owner_identity.signed(seat), update_modified=False)
    else:
        owner_identity.ended(account)
    owner_identity.forget()
    return seat


def new_code():
    return "".join(secrets.choice("0123456789") for _digit in range(8))
