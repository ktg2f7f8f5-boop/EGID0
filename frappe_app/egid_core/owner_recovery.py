"""The only way to name, change, bring back or end the one owner of the site.

It runs on the server only: bench --site <site> egid-owner-recovery. See docs/security/OWNER_RECOVERY.md
Whoever runs it signs with the own account and says why. A second person signs too: the owner who stands now, or another administrator. Where nobody can, the reason for that is kept.
A backup is taken and read before anything changes. The change and its record are stored together or not at all.
The record is sealed with the key of the site, so a change behind the application shows. It does not stop somebody who holds the server.
"""
import getpass
import gzip
import hashlib
import hmac
import json
import os
import re
import socket

import frappe
from frappe.utils import cint, now_datetime

from egid_core import conflicts, database_setting
from egid_core import money_seats as seats
from egid_core import owner_identity as identity
from egid_core.governance import _write
from egid_core.logs import security_log

RULE = "owner_recovery"
ACTIONS = ("restore", "revoke", "confirm")
SHORTEST = 15  # characters of a reason that somebody can still understand in a year
NEEDED = ("tabUser", "tabHas Role", "tabEGID Governance Log", "__Auth")


class Refused(frappe.PermissionError):
    pass


def _refuse(account, operator, why):
    """Every refused attempt stays on record, also when nothing else is stored."""
    from egid_core import refusals

    frappe.db.rollback()
    refusals.record(RULE, why, user=operator or "server", record_type="User", record_name=account)
    raise Refused(why)


def _signs(account, password, target, operator, who):
    from frappe.utils.password import check_password

    try:
        if not password or check_password(account, password, delete_tracker_cache=False) != account:
            raise frappe.AuthenticationError
    except frappe.AuthenticationError:
        _refuse(target, operator, f"{who} did not sign with the right password")


def snapshot(account):
    """What the account may do, without any secret in it."""
    row = frappe.db.get_value("User", account, ["enabled", "user_type", "login_after", "login_before", "restrict_ip", "api_key"], as_dict=True)
    if not row:
        return None
    return {"enabled": cint(row.enabled), "user_type": row.user_type, "roles": sorted(identity.stored_roles(account)), "role_profiles": sorted(frappe.get_all("User Role Profile", {"parent": account, "parenttype": "User"}, pluck="role_profile")),
            "sign_in_hours": [row.login_after or 0, row.login_before or 0], "sign_in_addresses_limited": bool(row.restrict_ip), "has_api_key": bool(row.api_key), "bound": identity.owner_account(account),
            "limits_to_single_records": frappe.db.count("User Permission", {"user": account}), "seat": seats.confirmed(account), "second_sign_in_step": bool(frappe.db.exists("DefaultValue", {"defkey": f"{account}_otpsecret"}))}


def checked_backup():
    """A new copy of the database, read to its end. Without it there would be no way back from this step either."""
    from frappe.utils.backups import decrypt_backup, get_or_generate_backup_encryption_key, new_backup

    made = new_backup(ignore_files=True, force=True)
    path = made.backup_path_db
    if frappe.get_system_settings("encrypt_backup"):
        with decrypt_backup(path, get_or_generate_backup_encryption_key()):
            found, ended = _read_dump(path)
    else:
        found, ended = _read_dump(path)
    missing = [table for table in NEEDED if table not in found]
    if missing or not ended:
        raise ValueError("the copy is not whole: " + (", ".join(missing) or "its end is missing"))
    with open(path, "rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    return {"file": os.path.basename(path), "bytes": os.path.getsize(path), "sha256": digest, "key_of_the_site": "in the site configuration, kept apart from this copy"}


def _read_dump(path):
    found, last = set(), ""
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if line.startswith("CREATE TABLE"):
                found.update(re.findall(r"CREATE TABLE (?:IF NOT EXISTS )?`([^`]+)`", line))
            last = line.strip() or last
    return found, "Dump completed" in last


def recover(action, account, operator, operator_password, reason, second=None, second_password=None, alone=None, new_password=None, without_backup=None, reset_two_step=False, seat=None):
    """restore: this account is the owner, working and confirmed. Whoever was the owner before is not any more. revoke: the site has no owner until the next restore.
    confirm: one confirmation from before this version, looked at and signed by a person."""
    if getattr(frappe.local, "request", None) or getattr(frappe.local, "job", None):
        _refuse(account, frappe.session.user, "asked for outside the server console")
    conflicts.install()
    if wrong := database_setting.differs():
        _refuse(account, operator, "the database server is not set up as EGID needs it: " + ", ".join(f"{name}={value}" for name, value in sorted(wrong.items())))
    account, operator, second = (name and identity.as_stored(name) for name in (account, operator, second))  # one person in two spellings is one person
    if action not in ACTIONS:
        _refuse(account, operator, "unknown step")
    from frappe.utils.file_lock import LockTimeoutError
    from frappe.utils.synchronization import filelock

    try:
        with filelock("egid_owner_recovery", timeout=2):  # one at a time: who may sign, the signatures, the decision, the backup and the change
            try:
                return _decided(action, account, operator or "", operator_password, reason, second, second_password, alone, new_password, without_backup, reset_two_step, seat)
            except Refused:
                raise
            except Exception as error:  # also a deadlock, a lock that nobody let go, or a file that cannot be stored
                _refuse(account, operator, f"it stopped before its end ({type(error).__name__}: {str(error)[:160]}). Look with check who is the owner now. If the change is not there, run the same command again")
    except LockTimeoutError:
        _refuse(account, operator, "another recovery is running. Look again when it is over")


def _decided(action, account, operator, operator_password, reason, second, second_password, alone, new_password, without_backup, reset_two_step, seat):
    frappe.db.commit()  # we see what is true now
    identity.forget()
    _signs(operator, operator_password, account, operator, "the operator")
    if operator != "Administrator" and not _administrator(operator):
        _refuse(account, operator, "the operator is no enabled administrator of the site")
    reason, alone, without_backup = (" ".join(str(text or "").split()) for text in (reason, alone, without_backup))
    if len(reason) < SHORTEST:
        _refuse(account, operator, f"no reason of at least {SHORTEST} characters")
    if not frappe.db.exists("User", account) or account in ("Administrator", "Guest"):
        _refuse(account, operator, "no such account")
    if account == operator and action != "restore":
        _refuse(account, operator, "nobody does this for the own account")
    before_owner = identity.owner()
    if action == "revoke" and account != before_owner:
        _refuse(account, operator, "this account is not the owner")
    if second:
        if second not in _who_could_sign(account, operator):
            _refuse(account, operator, "the second person is neither the owner nor another administrator")
        _signs(second, second_password, account, operator, "the second person")
    else:
        _goes_alone(action, account, operator, alone, _who_could_sign(account, operator))
    if action == "confirm":
        _worth_confirming(account, seat, operator)
    if without_backup and (action != "restore" or len(without_backup) < SHORTEST):
        _refuse(account, operator, "only a restore goes on without a backup, and only with a reason")
    if without_backup and not second:
        _refuse(account, operator, "one person alone does not go on without a backup")
    try:
        backup = {"skipped_because": without_backup} if without_backup else checked_backup()
    except Exception as error:
        _refuse(account, operator, f"no whole backup ({type(error).__name__}: {str(error)[:120]})")
    return _carry_out(action, account, operator, reason, second, alone, new_password, reset_two_step, seat, backup, before_owner)


def _goes_alone(action, account, operator, alone, others):
    """One signature. A restore is the emergency: it goes on, and says how many could have signed. A confirmation can wait for the second person."""
    if action == "revoke":
        _refuse(account, operator, "a second person has to sign. Without one, name another owner instead")
    if len(alone) < SHORTEST:
        _refuse(account, operator, f"{len(others)} others could sign. Without a second signature the reason for that is needed")
    if action == "confirm" and others:
        _refuse(account, operator, f"{len(others)} others could sign. One of them has to")


def _carry_out(action, account, operator, reason, second, alone, new_password, reset_two_step, seat, backup, before_owner):
    from egid_core.account_sessions import end_sessions

    touched = [name for name in dict.fromkeys((account, before_owner if action == "restore" else None)) if name and frappe.db.exists("User", name)]
    frappe.set_user(operator)
    for name in touched:
        end_sessions(name)  # first, because it stores by itself
    frappe.db.commit()  # we see what is true now
    frappe.clear_cache()
    identity.forget()
    mended = identity.mended()
    if identity.owner() != before_owner:
        _refuse(account, operator, "somebody else named the owner in the same moment. Look again")
    frappe.db.commit()  # the lines above have read already, and what they saw would be seen again below. The first look of the new step is the one that waits
    others = _who_could_sign(account, operator, held=True)  # from here on nobody becomes one or stops being one until this is stored
    if operator != "Administrator" and not _administrator(operator):
        _refuse(account, operator, "the operator may not sign any more")
    if second and second not in others:
        _refuse(account, operator, "the second person may not sign any more")
    if not second:
        _goes_alone(action, account, operator, alone, others)
    if action == "confirm":
        _worth_confirming(account, seat, operator)
    after_owner = {"restore": account, "revoke": None}.get(action, account if identity.OWNER in seats.money_roles(account) else before_owner)
    before = {name: snapshot(name) for name in touched}
    try:
        with identity.as_if(None):
            for name in touched if action != "confirm" else ():
                _close_seats(name, reason)
                if name != account or action == "revoke":
                    _take_role(name)
            if action == "restore":
                _restore(account, new_password, reset_two_step)
        with identity.as_if(after_owner):
            if action == "restore":
                seats.store(account, "Confirmed", decided_by="server recovery", decided_on=now_datetime(), decision_note=reason)
            elif action == "confirm":
                _confirm(seat)
            for name in touched:
                frappe.clear_cache(user=name)
            after = {name: snapshot(name) for name in touched}
            if action == "restore" and not identity.owner_ready() or action != "revoke" and not after[account]["seat"] or any(identity.OWNER in after[name]["roles"] for name in touched if name != after_owner):
                raise ValueError("the account is not as it should be")
            entry = {"step": action, "reason": reason, "operator": operator, "second_signature": second or None, "signed_alone_because": None if second else alone,
                     "signatures": {"others_who_could_sign": len(others), "others_who_signed": int(bool(second)), "others_who_did_not": len(others) - int(bool(second))}, "owner_before": before_owner, "owner_after": after_owner,
                     "server_user": _server_user(), "server": socket.gethostname(), "password_set": bool(new_password), "second_sign_in_step_reset": bool(reset_two_step), "confirmation": seat, "file_on_the_server_began_anew": mended, "backup": backup, "before": before, "after": after}
            entry["integrity"] = integrity(entry, _last_integrity())
            _write(frappe.get_doc("User", account), "State changed", {"owner_recovery": entry}, sorted({field for name in touched for field in after[name] if after[name][field] != before[name][field]}), True)
            record = frappe.get_all("EGID Governance Log", {"record_type": "User", "record_name": account, "action": "State changed"}, pluck="name", order_by="creation desc", limit=1)[0]
            _tell(touched, action, None if second else len(others))
            frappe.db.commit()
    except Exception as error:
        _refuse(account, operator, f"nothing was changed ({type(error).__name__}: {str(error)[:160]})")
    if after_owner != before_owner or action != "confirm":
        try:
            identity.set_owner(after_owner)  # last. If the server stops just before this line, nobody is the owner, and the same command is run again
        except Exception as error:
            now = "The file names the right one already, and a power cut could still undo that" if identity.owner() == after_owner else "Nobody is the owner now"
            _refuse(account, operator, f"the account is ready, and the file on the server that names the owner could not be stored for good ({type(error).__name__}: {error}). {now}. Mend that, and run the same command again")
    for name in touched:
        end_sessions(name)
        frappe.clear_cache(user=name)
    frappe.db.commit()
    security_log("egid_security").warning(frappe.as_json({"event": "owner_recovery", "step": action, "record": record, "operator": operator, "seal": entry["integrity"]["seal"]}, indent=None))  # a second trace, outside the database
    return {**entry, "account": account, "record": record}


def _administrator(account):
    """Approved and not ended. The signature is not asked for here, because the recovery is also for a site that lost the owner's file, and with it every signature.
    A site without an owner and without one approved administrator has nobody else to begin with than who holds the role. All of this needs the shell of the server."""
    approved = frappe.get_all("EGID Role Grant", {"role": "System Manager", "status": "Confirmed"}, pluck="account", limit=0)
    return cint(frappe.db.get_value("User", account, "enabled")) and "System Manager" in identity.stored_roles(account) and (account in approved or not approved and not identity.owner())


def _who_could_sign(account, operator, held=False):
    """The owner who stands now, or an administrator who is somebody else. Not whoever is being helped: that would be one person twice.
    `held`: the rows this depends on stay as they are until the step is stored or undone."""
    if held:
        frappe.db.sql("select name from tabUser where enabled = 1 and user_type = 'System User' for update")  # accounts first and then their roles, in the order in which Frappe stores them
        frappe.db.sql("select name from `tabHas Role` where parenttype = 'User' and role = 'System Manager' for update")
    people = {row.parent for row in frappe.get_all("Has Role", {"role": "System Manager", "parenttype": "User"}, ["parent"], limit=0)} - {"Administrator"}
    if identity.owner() and cint(frappe.db.get_value("User", identity.owner(), "enabled")):
        people.add(identity.owner())
    return sorted(name for name in people - {account, operator} if name == identity.owner() or _administrator(name))


def _worth_confirming(account, seat, operator):
    """A person signs for it, and still nothing is signed that contradicts itself."""
    found = next((row for row in identity.candidates() if row["seat"] == seat and row["account"] == account), None)
    if not found:
        _refuse(account, operator, "this confirmation does not wait. See: egid-owner-recovery candidates")
    if not found["account_unchanged_since"]:
        _refuse(account, operator, "the account changed after this confirmation. It has to be given again")
    if not found["in_the_governance_log"]:
        _refuse(account, operator, "the governance log knows nothing of this confirmation. It has to be given again")
    if identity.OWNER in found["roles"].split(", ") and identity.owner() not in (None, account):
        _refuse(account, operator, "the site has another owner. Use restore to name this one instead")


def _confirm(seat):
    from egid_core.workflow_flags import preserve_workflow_flags

    doc = frappe.get_doc(seats.SEAT, seat)
    doc.update(identity.signed(doc))
    with preserve_workflow_flags("egid_contracting_action"):
        doc.save(ignore_permissions=True)


def integrity(entry, previous):
    """A seal for this one record at once, because the daily seal of the log leaves the last hour open. It holds the seal of the recovery before it."""
    return {"after": previous, "seal": seats._keyed("owner recovery", {key: value for key, value in entry.items() if key != "integrity"}, previous)}


def _entries():
    rows = frappe.get_all("EGID Governance Log", {"record_type": "User", "action": "State changed", "changes": ["like", '%"owner_recovery"%']}, ["name", "changes"], order_by="creation asc, name asc", limit=0)
    return [(row.name, _read_entry(row.changes)) for row in rows]


def _read_entry(text):
    """A record that somebody damaged reads as an empty one. The check names it, and it never stops the only way back."""
    try:
        entry = json.loads(text)["owner_recovery"]
        return entry if isinstance(entry, dict) else {}
    except (ValueError, KeyError, TypeError):
        return {}


def _kept(entry):
    kept = entry.get("integrity")
    return kept if isinstance(kept, dict) and isinstance(kept.get("seal"), str) else {}


def _last_integrity():
    entries = _entries()
    return _kept(entries[-1][1]).get("seal") if entries else None


def broken_records():
    """Recoveries whose record was changed behind the application, or whose neighbour is missing."""
    broken, previous = [], None
    for name, entry in _entries():
        kept = _kept(entry)
        if kept.get("after") != previous or not hmac.compare_digest(kept.get("seal", "").encode(), integrity(entry, kept.get("after"))["seal"].encode()):
            broken.append(name)
        previous = kept.get("seal")
    return broken


def _server_user():
    return " as ".join(dict.fromkeys(filter(None, (os.environ.get("SUDO_USER"), getpass.getuser()))))


def _close_seats(account, reason):
    from egid_core.workflow_flags import preserve_workflow_flags

    with preserve_workflow_flags("egid_contracting_action"):
        for name in frappe.get_all(seats.SEAT, {"account": account, "status": ["in", ["Awaiting Owner", "Confirmed"]]}, pluck="name"):
            doc = frappe.get_doc(seats.SEAT, name)
            doc.update({"status": "Closed", "closed_by": "server recovery", "closing_note": reason, "code": None, "binding": None})
            doc.save(ignore_permissions=True)
    identity.ended(account)


def _restore(account, new_password, reset_two_step):
    from egid_core.security import EXTERNAL_ACTOR_ROLES, INTERNAL_ACTOR_ROLES

    from frappe.utils.password import remove_encrypted_password

    if cint(frappe.db.get_value("Role", identity.OWNER, "disabled")):
        role = frappe.get_doc("Role", identity.OWNER)
        role.disabled = 0
        role.save(ignore_permissions=True)
    frappe.db.delete("User Permission", {"user": account})  # a limit to single records hides the others
    remove_encrypted_password("User", account, "api_secret")
    person = frappe.get_doc("User", account)
    if identity.OWNER not in identity.profile_roles(row.role_profile for row in person.role_profiles) or person.role_profile_name:
        person.set("role_profiles", [])
        person.role_profile_name = None
    others = (INTERNAL_ACTOR_ROLES | EXTERNAL_ACTOR_ROLES) - {identity.OWNER}
    person.set("roles", [{"role": role} for role in dict.fromkeys([identity.OWNER, *(row.role for row in person.roles)]) if role not in others])
    person.update({"enabled": 1, "user_type": "System User", "login_after": 0, "login_before": 0, "restrict_ip": None, "api_key": None})
    if new_password:
        person.new_password = new_password
    person.save(ignore_permissions=True)
    if reset_two_step:  # a lost phone without recovery codes. The next sign-in sets it up again
        for key in ("otpsecret", "otplogin", "recovery"):
            frappe.db.delete("DefaultValue", {"defkey": f"{account}_{key}"})
    frappe.clear_cache(user=account)


def _take_role(account):
    person = frappe.get_doc("User", account)
    person.set("role_profiles", [])
    person.role_profile_name = None
    person.set("roles", [{"role": row.role} for row in person.roles if row.role != identity.OWNER])
    person.save(ignore_permissions=True)


def _tell(touched, action, alone_among=None):
    from egid_core.notices import _send, _staff

    if alone_among is not None:
        _send(frappe.get_doc("User", touched[0]), {*touched, *_staff("System Manager", "EGID Read Only Auditor")}, "One person alone used the server's written recovery on the owner's account: {0}. Others who could have signed: {1}", action, alone_among, include_actor=True)
        return
    _send(frappe.get_doc("User", touched[0]), {*touched, *_staff("System Manager", "EGID Read Only Auditor")}, "The server's written recovery was used on the owner's account: {0}", action, include_actor=True)
