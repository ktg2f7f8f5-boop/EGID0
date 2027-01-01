"""A daily seal over the governance log. A record that is removed or changed behind the application no longer matches its seal."""
import hashlib
import hmac
import json

import frappe
from frappe import _
from frappe.utils import add_to_date, get_datetime, now_datetime

from egid_core.egid_governance.doctype.egid_governance_log.egid_governance_log import WRITER
from egid_core.governance import LOG

SEAL = "EGID Log Seal"
FIELDS = ("name", "creation", "logged_at", "action", "record_type", "record_name", "user", "roles", "changes", "edited_fields", "reason_recorded")
REFUSED = ("rule", "reason", "operation", "channel", "target_account", "request_id")  # sealed for refusals only, so that older seals still match
LEFT = ("Exported", "Opened", "Emailed")
TO = ("recipient", "approved_by")  # sealed where one of them stands, for the same reason


def _digest(start, end, previous):
    """The key lives in the site configuration, so the database alone cannot produce a matching seal."""
    from frappe.utils.password import get_encryption_key

    seal = hmac.new(get_encryption_key().encode(), (previous or "").encode(), hashlib.sha256)
    rows = frappe.get_all(LOG, filters=[["creation", ">", start], ["creation", "<=", end]], fields=[*FIELDS, *REFUSED, *TO], order_by="creation asc, name asc", limit=0)
    for row in rows:
        fields = (*FIELDS, *REFUSED) if row.action in ("Refused", *LEFT) else FIELDS
        if any(row[field] for field in TO):
            fields = (*fields, *TO)
        seal.update(json.dumps([str(row[field] or "") for field in fields], ensure_ascii=False).encode())
    return seal.hexdigest(), len(rows)


def _seals():
    return frappe.get_all(SEAL, fields=["name", "sealed_from", "sealed_until", "entries", "digest"], order_by="sealed_until asc", limit=0)


def seal_log(until=None):
    """One hour stays open, so an action that is still being saved is never sealed out."""
    # One at a time: two seals over the same hours would look like a broken log.
    frappe.db.sql("select name from `tabDocType` where name = %s for update", SEAL)
    last = next(iter(frappe.db.sql(f"select sealed_until, digest from `tab{SEAL}` order by sealed_until desc limit 1 for update", as_dict=True)), None)
    start = last.sealed_until if last else get_datetime("2000-01-01")
    end = get_datetime(until) if until else add_to_date(now_datetime(), hours=-1)
    if end <= start:
        return None
    digest, entries = _digest(start, end, last and last.digest)
    if not entries:
        return None
    seal = frappe.get_doc({"doctype": SEAL, "sealed_from": start, "sealed_until": end, "entries": entries, "digest": digest})
    seal.flags.writer = WRITER
    return seal.insert(ignore_permissions=True).name


@frappe.whitelist(methods=["GET"])
def verify_log():
    from egid_core.security import _deny

    roles = set(frappe.get_roles())
    if frappe.session.user != "Administrator" and not roles.intersection({"EGID Owner", "EGID Read Only Auditor", "System Manager"}):
        _deny("governance_log_verification", frappe.session.user, roles, "auditor_role_required")
    previous, broken, total = None, [], 0
    for seal in _seals():
        digest, entries = _digest(seal.sealed_from, seal.sealed_until, previous)
        total += entries
        if not hmac.compare_digest(digest, seal.digest):
            broken.append({"from": str(seal.sealed_from), "until": str(seal.sealed_until), "sealed": seal.entries, "found": entries})
        # Later seals are checked against the stored one, so a single break is reported once and in its own place.
        previous = seal.digest
    from egid_core.owner_recovery import broken_records

    return {"entries": total, "seals": len(_seals()), "broken": broken, "owner_recoveries_changed": broken_records()}


def sealed(moment, known):
    """Does this moment of the log lie under a seal that still matches? `known` keeps the seals that were compared already: each one reads its part of the log."""
    seals = _seals()
    for number, seal in enumerate(seals):
        if seal.sealed_from < moment <= seal.sealed_until:
            if number not in known:
                digest, _entries = _digest(seal.sealed_from, seal.sealed_until, seals[number - 1].digest if number else None)
                known[number] = hmac.compare_digest(digest, seal.digest)
            return known[number]
    return False


def daily():
    seal_log()
    if frappe.db.exists(SEAL, {}):
        result = verify_log()
        if result["broken"]:
            from egid_core.notices import _staff
            from egid_core.reminders import _remind

            seal = frappe._dict(doctype=SEAL, name=frappe.db.get_value(SEAL, {"sealed_until": result["broken"][0]["until"]}))
            _remind(seal, _staff("EGID Owner", "EGID Read Only Auditor", "System Manager"), "The governance log does not match its seal of {0}. Open the log and investigate.",
                    result["broken"][0]["until"][:10])
