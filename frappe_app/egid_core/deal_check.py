"""A deal is completed by two people: the broker asks for it with the signed contract, and somebody who did not touch the deal compares the contract with it.

Below the limit that the owner set, the verification officer compares. From the limit on, in another currency, and as long as there is no limit, the owner does.
Where the owner wrote the deal, whatever its amount, a substitute does it whom the owner named before the deal was made. Without one the deal waits.
"""
import hashlib
from pathlib import Path

import frappe
from frappe import _
from frappe.utils import flt, get_datetime, now_datetime

DEAL = "EGID Brokerage Deal"
RULE = "EGID Deal Rule"
WAITING = "Awaiting Contract Check"
OWNER, VERIFIER = "EGID Owner", "EGID Verification Officer"
# What a request to complete a deal brings, and what its confirmation adds. Nobody writes these in a form.
ASKED = ("contract_file", "contract_hash", "requested_by", "requested_on")
CONFIRMED = ("confirmed_by", "confirmed_on", "confirmed_as", "limit_rule", "limit_amount", "limit_currency", "limit_from")
UNCHECKED = "completed_without_check"


def _rules(held):
    """What the owner of now decided. Decisions of somebody who was the owner before do not count. `held`: as it is stored at this moment, and nobody changes it until the step is
    stored. An ordinary read shows what was there when the request began, and the request may have waited since."""
    from egid_core.owner_identity import owner

    return frappe.db.sql(f"select name, kind, amount, currency, person, effective_from, ended_on, creation from `tab{RULE}` where set_by = %s order by effective_from desc, creation desc, name desc{' for update' if held else ''}",
                         owner() or "", as_dict=True)


def limit(held=False):
    """The limit that counts now."""
    return next((rule for rule in _rules(held) if rule.kind == "Limit" and rule.effective_from <= now_datetime()), None)


def is_substitute(person, deal, held=False):
    """Named before the deal was made, and still named."""
    return any(rule.kind == "Substitute" and rule.person == person and not rule.ended_on and rule.effective_from <= get_datetime(deal.creation) for rule in _rules(held))


def touched(deal):
    """Everybody who wrote the deal or its offer, or asked for the completion."""
    from egid_core.governance import _writers

    offer = frappe.get_doc("EGID Brokerage Offer", deal.accepted_offer)
    return {deal.owner, deal.requested_by, offer.owner, *_writers(deal), *_writers(offer)} - {None, ""}


def _refuse(rule, reason, deal):
    from egid_core.security import _deny, _roles_for

    user = frappe.session.user
    frappe.msgprint(reason)
    _deny("brokerage_deal_confirmation", user, _roles_for(user), rule)


def _still_seated(user, deal):
    """The confirmation of the person, as it is stored at this moment, and held."""
    from egid_core.money_seats import SEAT

    if not frappe.db.sql(f"select name from `tab{SEAT}` where account = %s and status = 'Confirmed' for update", user):
        _refuse("deal_seat_ended", _("The confirmation of this account has ended."), deal)


def require_checker(deal, held=False):
    """Whoever compares this one deal with its contract. Answers in which place the person stands, and which limit counted. `held`: for the step itself, see _rules."""
    from egid_core.owner_identity import owner
    from egid_core.security import require_owner_approver, require_verification_officer

    user, now, people = frappe.session.user, limit(held), touched(deal)
    small = bool(now and deal.currency == now.currency and flt(deal.agreed_amount) < flt(now.amount))
    if OWNER in frappe.get_roles(user):
        require_owner_approver("brokerage_deal_confirmation")
        place = "Owner"
    else:
        require_verification_officer("brokerage_deal_confirmation")
        place = "Verification Officer"
        if owner() in people:
            if not is_substitute(user, deal, held):
                _refuse("deal_substitute_needed", _("The owner wrote this deal. Only a substitute whom the owner named before the deal was made can confirm it."), deal)
            place = "Substitute of the Owner"
        elif not small:
            _refuse("deal_owner_needed", _("The owner confirms this deal: its amount reaches the limit, its currency is another one, or no limit is set."), deal)
    if user in people:
        _refuse("deal_own_work", _("The person who prepared this record cannot approve it. Another authorized person must do it."), deal)
    if held and place != "Owner":
        _still_seated(user, deal)
    return place, now


def take(deal, file_url):
    """The broker sends a private file, their own or one of this deal. From here on it belongs to the deal."""
    own = file_url and frappe.db.get_value("File", {"file_url": file_url, "attached_to_name": ["is", "not set"], "is_private": 1, "owner": frappe.session.user})
    if own:
        file = frappe.get_doc("File", own)
        file.attached_to_doctype, file.attached_to_name, file.attached_to_field = DEAL, deal.name, "contract_file"
        file.save(ignore_permissions=True)
    return contract(deal, file_url)


def contract(deal, file_url):
    """What the file of the contract holds now, as a digest. The file is private and belongs to this deal."""
    name = file_url and frappe.db.get_value("File", {"file_url": file_url, "attached_to_doctype": DEAL, "attached_to_name": deal.name, "is_private": 1})
    path = Path(frappe.get_doc("File", name).get_full_path()) if name else None
    if not path or not path.is_file():
        frappe.throw(_("Attach the signed contract to this deal as a private file."))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stands(deal):
    """Whether the confirmation of a completed deal still counts. What was completed before this rule is marked, and stays."""
    if deal.get(UNCHECKED):
        return True
    if not (deal.status == "Completed" and deal.confirmed_by and deal.contract_hash) or deal.confirmed_by in (deal.owner, deal.requested_by):
        return False
    try:
        return contract(deal, deal.contract_file) == deal.contract_hash
    except frappe.ValidationError:
        frappe.clear_last_message()
        return False


def require_stands(deal):
    """Before a commission, a receipt, its approval or a project is built on the deal."""
    if not stands(frappe.get_doc(DEAL, deal) if isinstance(deal, str) else deal):
        frappe.throw(_("The confirmation of this deal does not count any more: its contract is missing or was changed."))


def keep_steps(deal, previous):
    """Deal: validate. The steps are written by the steps alone, and what waits or is completed stays as it is."""
    steps = {"status", "closed_on", "agreement_reference", UNCHECKED, *ASKED, *CONFIRMED}
    changed = {field.fieldname for field in deal.meta.fields if (deal.has_value_changed(field.fieldname) if previous else deal.get(field.fieldname))}
    acting = getattr(frappe.flags, "egid_brokerage_workflow_action", False)
    if UNCHECKED in changed or changed & {*ASKED, *CONFIRMED} and not acting:
        frappe.throw(_("Deal completion and status changes must use the EGID brokerage workflow."))
    if previous and previous.status != "Pending" and changed - {"notes"} - (steps if acting else set()):
        frappe.throw(_("This deal waits for its check or is completed, so it does not change. Take it back first."))


def is_checking(deal, previous):
    """Whether this save is the step of whoever compares, which is no work of a broker."""
    return bool(previous and previous.status == WAITING and getattr(frappe.flags, "egid_deal_check", None) == deal.name)


def is_result_of_check(field, name):
    """The mandate and the case are closed by whoever confirmed their deal, in the same step."""
    checked = getattr(frappe.flags, "egid_deal_check", None)
    return bool(checked and frappe.db.exists(DEAL, {"name": checked, field: name, "status": "Completed", "confirmed_by": frappe.session.user}))


def mark_old_once():
    """after_migrate. What was completed without a check is marked once and not changed otherwise."""
    if frappe.db.get_default("egid_old_deals_marked"):
        return
    from egid_core.governance import _write

    for name in frappe.get_all(DEAL, {"status": "Completed", "confirmed_by": ["is", "not set"], UNCHECKED: 0}, pluck="name", limit=0):
        frappe.db.set_value(DEAL, name, UNCHECKED, 1, update_modified=False)
        _write(frappe._dict(doctype=DEAL, name=name), "State changed", {UNCHECKED: [0, 1]})
    frappe.db.set_default("egid_old_deals_marked", str(now_datetime()))


def deal_query(user=None):
    """A verification officer sees deals only while they wait, and those that they confirmed. For the others the roles decide."""
    user = user or frappe.session.user
    roles = set(frappe.get_roles(user))
    if user == "Administrator" or VERIFIER not in roles or roles & {OWNER, "System Manager", "EGID Brokerage Officer", "EGID Read Only Auditor"}:
        return None
    return f"(`tab{DEAL}`.status = '{WAITING}' or `tab{DEAL}`.confirmed_by = {frappe.db.escape(user)})"


def deal_has_permission(doc, user=None, ptype=None):
    user = user or frappe.session.user
    return True if deal_query(user) is None or doc is None or doc.get("status") == WAITING or doc.get("confirmed_by") == user else False
