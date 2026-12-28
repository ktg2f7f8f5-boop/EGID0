"""The holder asks with a new password, the owner confirms with the code that the holder tells them."""
import hmac
from functools import wraps

import frappe
from frappe import _
from frappe.core.doctype.user.user import update_password as frappe_update_password
from frappe.utils import now_datetime

from egid_core import money_seats as seats
from egid_core import owner_identity
from egid_core.api.v1.contracting import _decision, _different, _load, _reason
from egid_core.api.v1.master_data import _save
from egid_core.database_setting import require_safe_database
from egid_core.security import _deny, _roles_for, has_conflicted_egid_roles, record_refusal, require_owner_approver


def _too_late(name):
    record_refusal("money_seat", "another request decided in the same moment", frappe._dict(doctype=seats.SEAT, name=name))
    frappe.throw(_("This was changed in the same moment by somebody else. Nothing was saved. Look at the list again."), frappe.PermissionError)


def whole_or_nothing(step):
    """MariaDB tells the second of two requests that a seat changed since it began. Everything this request wrote is taken back,
    also what it would have done after the commit, and the request ends as a refusal on record. It never goes on from there."""
    @wraps(step)
    def runs(name, *args, **kwargs):
        require_safe_database("money_seat")
        try:
            return step(name, *args, **kwargs)
        except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
            frappe.db.rollback()
            owner_identity.forget()
        _too_late(name)
    return runs


@frappe.whitelist(methods=["GET"])
def my_money_seat():
    account = frappe.session.user
    if not seats.money_roles(account):
        return {"needed": False}
    waiting = frappe.db.get_value(seats.SEAT, {"account": account, "status": "Awaiting Owner", "seal": seats.fingerprint(account)})
    return {"needed": True, "status": "Confirmed" if seats.confirmed(account) else "Awaiting Owner" if waiting else "Not Confirmed", "signed_in_with_password": seats.signed_in_with_password(),
            "owner": owner_identity.owner_account(account)}


@frappe.whitelist(methods=["POST"])
def ask_for_money_seat(password, new_password):
    """The new password is set here by the holder, so that whoever opened the account does not know it any more."""
    account = frappe.session.user
    roles = _roles_for(account)
    if account in ("Guest", "Administrator") or not seats.money_roles(account) or has_conflicted_egid_roles(roles) or not seats.signed_in_with_password():
        _deny("money_seat_request", account, roles, "money_role_missing_or_conflicted_or_no_password_session")
    if owner_identity.OWNER in seats.money_roles(account):
        record_refusal("money_seat", "the confirmation of an owner is not asked for in the Desk")
        frappe.throw(_("The owner's account is confirmed by whoever holds the server, see the page on the owner's recovery."), frappe.PermissionError)
    if str(password or "") == str(new_password or ""):
        frappe.throw(_("Choose a password that nobody else knows and that was not used before."))
    _change_password(account, new_password, password)
    code = seats.new_code()
    seat = seats.store(account, "Awaiting Owner")
    _save(seat, code=seats._keyed(seat.name, code))
    return {"name": seat.name, "code": code}


@frappe.whitelist(methods=["POST"])
@whole_or_nothing
def decide_money_seat(name, decision, note, code=None):
    user = require_owner_approver("money_seat_decision")
    doc = _load(seats.SEAT, name, "Awaiting Owner")
    _different(user, doc.account)
    _not_the_owner(doc)
    note = _reason(note)
    if _decision(decision, "Confirmed", "Rejected") == "Confirmed":
        if not hmac.compare_digest(doc.code or "", seats._keyed(doc.name, "".join(str(code or "").split()))):
            _wrong_code(doc)
        if doc.seal != seats.fingerprint(doc.account):
            record_refusal("money_seat", "the account changed since it was asked for", doc)
            frappe.throw(_("The account changed after this request. Its holder has to ask again."), frappe.PermissionError)
    doc.update({"decided_by": user, "decided_on": now_datetime()})
    return _save(doc, status=decision, **(owner_identity.signed(doc) if decision == "Confirmed" else {}), decision_note=note, code=None)


def _not_the_owner(doc):
    """There is one owner. Who that is, changes on the server only."""
    if owner_identity.OWNER in (doc.roles or "").split(", ") or owner_identity.owner_account(doc.account):
        record_refusal("money_seat", "the confirmation of an owner is not decided in the Desk", doc)
        frappe.throw(_("There is one owner, and only whoever holds the server names another one."), frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
@whole_or_nothing
def close_money_seat(name, note):
    user = require_owner_approver("money_seat_close")
    doc = _load(seats.SEAT, name, "Awaiting Owner", "Confirmed")
    _not_the_owner(doc)
    owner_identity.ended(doc.account)
    return _save(doc, status="Closed", binding=None, closed_by=user, closing_note=_reason(note), code=None)


def _wrong_code(doc):
    """Counted for good, although the request is refused. After five the request is over."""
    over = doc.wrong_codes + 1 >= seats.WRONG_CODES
    _save(doc, wrong_codes=doc.wrong_codes + 1, **({"status": "Rejected", "code": None, "decision_note": "Too many wrong codes"} if over else {}))
    frappe.db.commit()
    record_refusal("money_seat", "wrong code", doc)
    frappe.throw(_("This is not the code of this request. Ask its holder again, by phone or face to face."), frappe.PermissionError)


def _change_password(account, new_password, old_password):
    """Frappe's own step: checks the old password and the rules for a new one, and signs the person in again."""
    answer = frappe_update_password(new_password=new_password, old_password=old_password, logout_all_sessions=1)
    if frappe.session.user == account:
        seats.mark_session()
    return answer


@frappe.whitelist(allow_guest=True)
def update_password(new_password, logout_all_sessions=0, key=None, old_password=None):
    """In place of Frappe's own. A holder who is signed in and knows the old password keeps the seat. A link from an e-mail breaks it."""
    account = frappe.session.user
    if key:
        return _by_link(new_password, key)
    if not old_password or account == "Guest" or not seats.signed_in_with_password():
        return frappe_update_password(new_password=new_password, logout_all_sessions=logout_all_sessions, old_password=old_password)
    held = bool(seats.money_roles(account)) and seats.confirmed(account)
    answer = _change_password(account, new_password, old_password)
    if owner_identity.owner_account(account):
        owner_identity.record_change(frappe.get_doc("User", account), {"password": ["kept secret", "changed by the holder"]})
    if held:
        seats.store(account, "Confirmed", decided_by=account, decided_on=now_datetime(), decision_note="The holder changed the password and knew the old one")
    return answer


def _by_link(new_password, key):
    """Whoever reads the mailbox has this link. It ends every session, and an owner has to be confirmed again."""
    account = frappe.db.get_value("User", {"reset_password_key": frappe.utils.sha256_hash(key)}) if key else None
    owner = owner_identity.owner_account(account)
    with owner_identity.opened_by_link(account):
        answer = frappe_update_password(new_password=new_password, logout_all_sessions=1, key=key)
    if account and seats.money_roles(account) and not frappe.db.get_value("User", account, "reset_password_key"):
        owner_identity.ended(account)  # also when somebody puts the old password back into the database
    if owner and not frappe.db.get_value("User", account, "reset_password_key"):
        from egid_core.notices import _send, _staff

        person = frappe.get_doc("User", account)
        owner_identity.record_change(person, {"password": ["kept secret", "changed by a link from an e-mail"]})
        _send(person, {account, *_staff("System Manager", "EGID Read Only Auditor")}, "The owner's password was changed by a link from an e-mail. The account has to be confirmed on the server again.", include_actor=True)
        frappe.local.login_manager.logout()  # what a link opened does not go on
        answer = "/login"
    return answer


@frappe.whitelist(methods=["POST"])
def enter_password_again(password):
    """Before an owner changes the own sign-in. The open session alone is not enough: somebody may have found it open."""
    from frappe.utils.password import check_password

    from egid_core.api.v1.account_security import _count

    account = frappe.session.user
    if account in ("Guest", "Administrator") or not owner_identity.by_password():
        _deny("password_again", account, _roles_for(account), "no_password_session")
    if _count(f"egid:password-again:{account}", 600) > seats.WRONG_CODES:
        frappe.throw(_("Too many attempts. Wait ten minutes."), frappe.PermissionError)
    try:
        check_password(account, password, delete_tracker_cache=False)
    except frappe.AuthenticationError:
        record_refusal("password_again", "wrong password", frappe._dict(doctype="User", name=account))
        frappe.throw(_("The password is wrong."), frappe.PermissionError)
    frappe.cache.delete_value(f"egid:password-again:{account}")
    owner_identity.prove_again()
    return {"seconds": owner_identity.AGAIN_SECONDS}
