"""The holder asks with a new password, the owner confirms with the code that the holder tells them."""
import hmac

import frappe
from frappe import _
from frappe.core.doctype.user.user import update_password as frappe_update_password
from frappe.utils import now_datetime

from egid_core import money_seats as seats
from egid_core.api.v1.contracting import _decision, _different, _load, _reason
from egid_core.api.v1.master_data import _save
from egid_core.security import _deny, _roles_for, has_conflicted_egid_roles, record_refusal, require_owner_approver


@frappe.whitelist(methods=["GET"])
def my_money_seat():
    account = frappe.session.user
    if not seats.money_roles(account):
        return {"needed": False}
    waiting = frappe.db.get_value(seats.SEAT, {"account": account, "status": "Awaiting Owner", "seal": seats.fingerprint(account)})
    return {"needed": True, "status": "Confirmed" if seats.confirmed(account) else "Awaiting Owner" if waiting else "Not Confirmed", "signed_in_with_password": seats.signed_in_with_password()}


@frappe.whitelist(methods=["POST"])
def ask_for_money_seat(password, new_password):
    """The new password is set here by the holder, so that whoever opened the account does not know it any more."""
    account = frappe.session.user
    roles = _roles_for(account)
    if account in ("Guest", "Administrator") or not seats.money_roles(account) or has_conflicted_egid_roles(roles) or not seats.signed_in_with_password():
        _deny("money_seat_request", account, roles, "money_role_missing_or_conflicted_or_no_password_session")
    if str(password or "") == str(new_password or ""):
        frappe.throw(_("Choose a password that nobody else knows and that was not used before."))
    _change_password(account, new_password, password)
    code = seats.new_code()
    seat = seats.store(account, "Awaiting Owner")
    _save(seat, code=seats._keyed(seat.name, code))
    return {"name": seat.name, "code": code}


@frappe.whitelist(methods=["POST"])
def decide_money_seat(name, decision, note, code=None):
    user = require_owner_approver("money_seat_decision")
    doc = _load(seats.SEAT, name, "Awaiting Owner")
    _different(user, doc.account)
    note = _reason(note)
    if _decision(decision, "Confirmed", "Rejected") == "Confirmed":
        if not hmac.compare_digest(doc.code or "", seats._keyed(doc.name, "".join(str(code or "").split()))):
            _wrong_code(doc)
        if doc.seal != seats.fingerprint(doc.account):
            record_refusal("money_seat", "the account changed since it was asked for", doc)
            frappe.throw(_("The account changed after this request. Its holder has to ask again."), frappe.PermissionError)
    return _save(doc, status=decision, decided_by=user, decided_on=now_datetime(), decision_note=note, code=None)


@frappe.whitelist(methods=["POST"])
def close_money_seat(name, note):
    user = require_owner_approver("money_seat_close")
    return _save(_load(seats.SEAT, name, "Awaiting Owner", "Confirmed"), status="Closed", closed_by=user, closing_note=_reason(note), code=None)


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
    if key or not old_password or account == "Guest" or not seats.signed_in_with_password():
        return frappe_update_password(new_password=new_password, logout_all_sessions=logout_all_sessions, key=key, old_password=old_password)
    held = bool(seats.money_roles(account)) and seats.confirmed(account)
    answer = _change_password(account, new_password, old_password)
    if held:
        seats.store(account, "Confirmed", decided_by=account, decided_on=now_datetime(), decision_note="The holder changed the password and knew the old one")
    return answer
