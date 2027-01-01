"""A sensitive role works when the owner approved it for this account, and not because it stands in the account.

An administrator of accounts gives roles, and Frappe, ERPNext and CRM write them on many ways. So the row of a role is only a request here. What it is worth is decided in two places
that do not rely on each other:
  1. `frappe.get_roles` names a sensitive role only with a signed approval behind it, see owner_identity.install(). Without one it reads "… Unconfirmed" and grants nothing.
  2. Every request, every job and every question about a right looks once more whether a sensitive role came through without an approval. Then the step ends there.
The approval is an EGID Role Grant. It is signed with the key of the site over the account, the role, the state of its sign-in and a generation that stands in the owner's file on the server,
as the seat about money is. A row that was written, copied or put back in the database fails.

What ends an approval at once, with the open sessions: the role goes, the owner takes it back, or somebody else than the holder changes how the account signs in.
Whoever works in the server console holds the site anyway and is outside of this.
"""
import hmac
import time
from functools import wraps

import frappe
from frappe import _
from frappe.utils import cint, get_datetime, now_datetime

from egid_core import owner_identity
from egid_core.finance_readers import SEATED
from egid_core.owner_identity import OWNER, live
from egid_core.security import UNAPPROVED, record_refusal, recorded

GRANT, ADMIN = "EGID Role Grant", "System Manager"
WAITS, CONFIRMED, REFUSED, WITHDRAWN, STOPPED = "Awaiting Owner", "Confirmed", "Refused", "Withdrawn", "Stopped"
UPDATE, SITE = "The update", "The site"  # who asked, or who confirmed, when it was no person
SOUND, ENDED, UNREAD = "Sound", "Ended", "Could not be read"  # what the approvals of an account are worth, see standing()
SINCE = "roles_since"  # in the owner's file: from here on nobody goes on without an approval
# Read one by one, for what they open. Every other role that is not named here, also one that somebody makes tomorrow, is sensitive.
ORDINARY = {
    "All", "Guest", "Desk User", "Employee", "Academics User", "Analytics", "Knowledge Base Contributor", "Knowledge Base Editor", "Fulfillment User",
    "EGID Client", "EGID Company", "EGID Expert", "EGID Consultant", "Customer", "Supplier"}  # these are people from outside, with their own way in


def sensitive(role):
    """The owner is named on the server, and the roles about money need a seat. Both are looked after elsewhere."""
    return bool(role) and role not in ORDINARY and role != OWNER and role not in SEATED and not role.endswith(UNAPPROVED)


def held(account):
    return {role for role in owner_identity.stored_roles(account) if sensitive(role)}


# -- the signature -------------------------------------------------------------------------------------------------
# How a person signs in, as owner_identity.SIGN_IN says it. Not the key of a link for a forgotten password: any visitor can ask for such a link, and would end the approvals of somebody else.
# What is done with that link changes the password, and the password is in here.
DOORS = ("name", *(field for field in owner_identity.SIGN_IN if field != "reset_password_key"))
SEALS = "role_seals_since"  # in the owner's file: from here on only this form of the seal counts


def fingerprint(account):
    """How this account signs in, read from the tables: a password is also changed without saving the user record. A field without a value reads the same, however it is stored."""
    from egid_core.money_seats import _keyed

    person = frappe.db.sql(f"select {', '.join(f'`{field}`' for field in DOORS)} from tabUser where name = %s", account)
    return _keyed("role", DOORS, [[str(value or "") for value in row] for row in person], *_secrets(account))


def _secrets(account):
    secrets = frappe.db.sql("select fieldname, password from `__Auth` where doctype = 'User' and name = %s and fieldname in ('password', 'api_secret') order by fieldname", account)
    doors = frappe.db.sql("select provider, userid, username from `tabUser Social Login` where parent = %s and parenttype = 'User' and provider != 'frappe' order by provider, userid", account)
    return [[list(row) for row in rows] for rows in (secrets, doors)]


def _fingerprint_of_stage_25(account):
    """Read once more by reseal(), and by nothing else."""
    from egid_core.money_seats import _keyed

    person = frappe.db.sql("select name, email, api_key from tabUser where name = %s", account)
    return _keyed("role", [[list(row) for row in person], *_secrets(account)])


def _key(account, role):
    return f"role|{account}|{role}"


def signature(grant):
    from egid_core.money_seats import _keyed

    return _keyed("role", CONFIRMED, cint(grant.generation), grant.name, grant.account, grant.role, grant.seal or "", grant.decided_by or "", str(get_datetime(grant.decided_on)) if grant.decided_on else "")


def _last(account, role):
    stored = frappe.db.sql(f"select max(generation) from `tab{GRANT}` where account = %s and role = %s", (account, role))[0][0]
    return max(cint(stored), cint((owner_identity.anchor()["generations"] or {}).get(_key(account, role))))


def signed(grant):
    """For an approval that is being given. The ones before it end as soon as this is stored."""
    grant.seal, grant.generation = fingerprint(grant.account), _last(grant.account, grant.role) + 1
    owner_identity._raise_when_stored(_key(grant.account, grant.role), grant.generation)
    return {"seal": grant.seal, "generation": grant.generation, "binding": signature(grant)}


def _sign(grant):
    grant.db_set(signed(grant), update_modified=False)


def _ended(account, role):
    owner_identity._raise_when_stored(_key(account, role), _last(account, role) + 1)


def file_failed(key, generation):
    """The owner's file could not be written, so what has to end loses its signature in the database. Called by owner_identity, which stores it."""
    _word, account, role = key.split("|", 2)
    frappe.db.sql(f"update `tab{GRANT}` set binding = '' where account = %s and role = %s and generation < %s", (account, role, generation))


def bound(grant):
    known = owner_identity.anchor()["generations"]
    return (grant.status == CONFIRMED and known is not None and cint(grant.generation) >= max(cint(known.get(_key(grant.account, grant.role))), 1)
            and hmac.compare_digest(grant.binding or "", signature(grant)))


def standing(account):
    """What the approvals of this account are worth now: one of three states, and the roles that work.
    SOUND: every approval holds, or there is none. ENDED: one of them does not hold any more. UNREAD: nobody can tell for now. No role works for as long as that lasts, and nothing ends by it."""
    try:
        rows = frappe.db.sql(f"select name, account, role, status, seal, generation, binding, decided_by, decided_on from `tab{GRANT}` where account = %s and status = %s", (account, CONFIRMED), as_dict=True)
        now = fingerprint(account) if rows else None
        if rows and owner_identity.anchor()["generations"] is None:
            raise ValueError(owner_identity.FILE)
        works = {row.role for row in rows if row.account == account and hmac.compare_digest(row.seal or "", now) and bound(row)}
        return ENDED if {row.role for row in rows} - works else SOUND, works
    except Exception:
        frappe.logger("egid_security").exception("the approved roles could not be read")
        return UNREAD, set()


def approved_now(account):
    """The sensitive roles that the owner approved for this account as it is now. Asked anew each time, and whatever goes wrong means none."""
    return standing(account)[1]


def before_own_change(account):
    """What goes on when the holder changes the own sign-in. When that cannot be read the step waits, because the change would end approvals that may be sound."""
    state, works = standing(account)
    if state == UNREAD:
        _later()
    return works


def _later():
    frappe.throw(_("The approvals of this account cannot be checked now. Nothing was changed. Try again in a few minutes."))


# -- the first place: what a role is worth ---------------------------------------------------------------------------
def approved(account):
    """The same, kept for this request and for a few seconds, so that a long job notices when it ends."""
    known, until = getattr(frappe.local, "egid_roles", None) or ({}, 0)
    if until < time.monotonic():
        known, until = {}, time.monotonic() + 5
        frappe.local.egid_roles = known, until
    if account not in known:
        known[account] = approved_now(account)
    return known[account]


def without_approval(roles, account):
    """Always a new list where something changes, because the one that comes in may be shared."""
    asked = {role for role in roles if sensitive(role)}
    left = asked - approved(account) if asked else asked
    return [role + UNAPPROVED if role in left else role for role in roles] if left else roles


# -- the second place: at the step --------------------------------------------------------------------------------------
def came_through(account):
    """A sensitive role that counts for this account, and that nobody approved."""
    if not live() or account in ("Guest", "Administrator"):
        return set()
    counts = {role for role in frappe.get_roles(account) if sensitive(role)}
    if not counts:
        return counts
    known, until = getattr(frappe.local, "egid_steps", None) or ({}, 0)
    if until < time.monotonic():
        known, until = {}, time.monotonic() + 2
        frappe.local.egid_steps = known, until
    if account not in known:
        known[account] = approved_now(account)
    return counts - known[account]


def guard_step():
    """Before every request, after Frappe knows who asks, and before every job."""
    account = frappe.session.user
    if left := came_through(account):
        record_refusal("role_grant", f"a role without the approval of the owner: {', '.join(sorted(left))}", frappe._dict(doctype="User", name=account))
        frappe.throw(_("A role of this account waits for the approval of the owner."), frappe.PermissionError)


def guard_job(method=None, kwargs=None, **_more):
    guard_step()


# -- who reads the lines of roles without asking what they are worth -----------------------------------------------------
def _managers(search):
    """Frappe writes to the administrators of accounts, also with the address of a backup."""
    def get_system_managers(only_name=False, *, only_email=False):
        found = search(only_name=only_name, only_email=only_email)
        out = {name for name in search(only_name=True) if ADMIN not in approved(name)}
        if not out:
            return found
        return [value for name, value in zip(search(only_name=True), found, strict=True) if name not in out]
    return get_system_managers


def _stock_mail(search):
    def get_email_list(company):
        found = search(company)
        people = dict(frappe.get_all("User", {"email": ["in", found or [""]]}, ["email", "name"], as_list=True, limit=0))
        return [address for address in found if {"Purchase Manager", "Stock Manager"} & (approved(people[address]) if address in people else set())]
    return get_email_list


def _same_rate(check):
    """ERPNext lets a role go past this limit, and looks at the line only. Whoever has the line without the approval is asked as somebody without a role."""
    def validate_line_items(self, *args, **kwargs):
        role, person = frappe.get_cached_value("Accounts Settings", "Accounts Settings", "role_to_override_stop_action"), frappe.session.user
        if person == "Administrator" or not role or role not in owner_identity.stored_roles(person) or role in frappe.get_roles(person):
            return check(self, *args, **kwargs)
        frappe.session.user = "Guest"  # only a comparison of rates happens in there, nothing is stored
        try:
            return check(self, *args, **kwargs)
        finally:
            frappe.session.user = person
    return validate_line_items


def install():
    """Loaded with the guard of the sessions, before every request and job."""
    import erpnext.controllers.accounts_controller as accounts
    import erpnext.stock.reorder_item as stock
    import frappe.utils.user as people

    owner_identity._instead(people, "get_system_managers", _managers)
    owner_identity._instead(stock, "get_email_list", _stock_mail)
    old = accounts.AccountsController.validate_line_items
    if not getattr(old, "egid", None):
        new = wraps(old)(_same_rate(old))
        new.egid = old
        accounts.AccountsController.validate_line_items = new


# -- the request -----------------------------------------------------------------------------------------------------
def store(account, role, status, asked_by, why="", **values):
    """Closes what stood there for this role before, and writes the new line."""
    from egid_core.workflow_flags import preserve_workflow_flags

    frappe.db.get_value("User", account, "name", for_update=True)
    close(account, role, STOPPED if status == WAITS else WITHDRAWN, "Replaced by a newer one")
    grant = frappe.get_doc({"doctype": GRANT, "account": account, "role": role, "status": status, "holder_name": frappe.db.get_value("User", account, "full_name"), "asked_by": asked_by,
                            "asked_on": now_datetime(), "why": why, **values})
    with preserve_workflow_flags("egid_contracting_action"):
        grant.insert(ignore_permissions=True)
    if status == CONFIRMED:
        _sign(grant)
    forget(account)
    return grant


def close(account, role, status, note):
    """Whatever stands open for this role. Returns whether an approval ended."""
    from egid_core.workflow_flags import preserve_workflow_flags

    ended = False
    for name in frappe.get_all(GRANT, {"account": account, "role": role, "status": ["in", [WAITS, CONFIRMED]]}, pluck="name"):
        grant = frappe.get_doc(GRANT, name)
        ended = ended or grant.status == CONFIRMED
        grant.update({"status": status, "binding": None, "closed_by": frappe.session.user, "closed_on": now_datetime(), "closing_note": note})
        with preserve_workflow_flags("egid_contracting_action"):
            grant.save(ignore_permissions=True)
    if ended:
        _ended(account, role)
    return ended


def forget(account):
    """What this request, and Frappe's lists of menus, knew about the person."""
    frappe.local.egid_roles = frappe.local.egid_steps = None
    frappe.local.role_permissions = {}
    frappe.clear_cache(user=account)


def reconcile(account, now, asker=None, new=(), why="New role"):
    """What the owner is asked, after the roles of an account were written. `now`: the roles that stand in it. `new`: those that did not stand there before."""
    if not frappe.db.exists("DocType", GRANT):
        return []
    from egid_core.account_sessions import end_sessions_after_commit

    now = {role for role in now if sensitive(role)}
    open_ones = {row.role: row.status for row in frappe.get_all(GRANT, {"account": account, "status": ["in", [WAITS, CONFIRMED]]}, ["role", "status"], order_by="creation asc", limit=0)}
    ended = [role for role in open_ones if role not in now and close(account, role, WITHDRAWN, "The role was taken from the account")]
    asker = asker or _asker(account)
    asked = [role for role in sorted(now) if asker and (role not in open_ones or role in new and open_ones[role] == CONFIRMED)]
    for role in asked:
        store(account, role, WAITS, asker, why)
    if ended:
        end_sessions_after_commit(account)
    if ended or asked:
        forget(account)
    return asked


def _asker(account):
    """Who wants it. Nobody asks for the own account, and a visitor asks for nothing. An invitation is the wish of whoever wrote it."""
    person = frappe.session.user
    if live() and person in ("Guest", "Administrator", account):
        for kind in ("User Invitation", "CRM Invitation"):
            if frappe.db.exists("DocType", kind) and (by := frappe.db.get_value(kind, {"email": account, "status": ["in", ["Pending", "Accepted"]]}, "invited_by", order_by="creation desc")) and by != account:
                return by if ADMIN in frappe.get_roles(by) else None
        return None
    return UPDATE if person == "Administrator" else person


# -- the account -----------------------------------------------------------------------------------------------------
@recorded
def roles_asked(doc, method=None):
    """User before_validate and validate, and one line of a role. Says at once what would not work later."""
    if not live() or frappe.flags.in_setup_wizard or frappe.flags.in_migrate:
        return
    if doc.doctype == "Has Role":
        if doc.parenttype == "User" and doc.parent == frappe.session.user and sensitive(doc.role) and doc.role not in owner_identity.stored_roles(doc.parent):
            _not_for_oneself([doc.role])
        return
    if method == "before_validate":
        doc.flags.egid_standing, doc.flags.egid_approved = standing(doc.name) if not doc.is_new() else (SOUND, set())
        doc.flags.egid_sign_in = None
    new = {row.role for row in doc.roles if sensitive(row.role)} - held(doc.name)
    if new and doc.name == frappe.session.user and getattr(frappe.local, "request", None):
        _not_for_oneself(new)
    before = doc.get_doc_before_save()
    if before and (fields := {*owner_identity.changed_sign_in(doc, before)} - {"reset_password_key"}):
        doc.flags.egid_sign_in = sorted({*fields, *(doc.flags.egid_sign_in or [])})  # Frappe takes the new password out of the record on the way
        if doc.flags.egid_standing == UNREAD and _own_hand(doc.name):
            _later()
        if "new_password" in fields and doc.flags.egid_approved and _own_hand(doc.name) and not owner_identity.proved_again() and getattr(frappe.local, "egid_by_link", None) != doc.name:
            frappe.throw(_("Change your password on the page for a new password, with the old one. In this form your roles would wait for the owner again."), frappe.PermissionError)


def _not_for_oneself(roles):
    frappe.throw(_("Nobody gives a role to the own account: {0}. Another administrator asks for it, and the owner decides.").format(", ".join(sorted(roles))), frappe.PermissionError)


def _own_hand(account):
    """The person, signed in with the own password. A session that was opened by acting as somebody has no such mark."""
    return account == frappe.session.user and owner_identity.by_password()


def roles_written(doc, method=None):
    """User on_update. The role stands in the account, and counts when the owner approves it."""
    if frappe.flags.in_setup_wizard or not live():
        return
    before = doc.get_doc_before_save()
    now, old = ({row.role for row in record.roles} if record else set() for record in (doc, before))
    if doc.flags.egid_sign_in and before:
        if _own_hand(doc.name):
            renew(doc.name, doc.flags.egid_approved or set())
        else:
            stop(doc.name, "The sign-in was changed by somebody else: " + ", ".join(doc.flags.egid_sign_in))
    if asked := reconcile(doc.name, now, new=now - old):
        frappe.msgprint(_("These roles work when the owner approved them: {0}").format(", ".join(asked)), alert=True)
    waiting = {role for role in now if sensitive(role)} - approved_now(doc.name)
    if waiting - set(asked) and not frappe.db.exists(GRANT, {"account": doc.name, "status": WAITS}):
        frappe.msgprint(_("These roles do nothing yet: {0}").format(", ".join(sorted(waiting))), alert=True)


def line_written(doc, method=None):
    """One line of a role, stored or deleted without its account."""
    if doc.parenttype != "User" or not live() or not sensitive(doc.role) or not doc.parent:
        return
    others = set(frappe.get_all("Has Role", {"parent": doc.parent, "parenttype": "User", "name": ["!=", doc.name]}, pluck="role"))
    gone = method == "on_trash"
    reconcile(doc.parent, others | (set() if gone else {doc.role}), new=set() if gone else {doc.role} - others)


def account_goes(doc, method=None, *args):
    """User on_trash and before_rename: another name is another account."""
    for role in frappe.get_all(GRANT, {"account": doc.name, "status": ["in", [WAITS, CONFIRMED]]}, pluck="role"):
        close(doc.name, role, WITHDRAWN, "The account was renamed or deleted")


def renew(account, roles):
    """The holder changed the own sign-in and is known: what was approved goes on."""
    for role in sorted(roles):
        old = frappe.get_all(GRANT, {"account": account, "role": role, "status": CONFIRMED}, ["asked_by", "decided_by", "decided_on", "decision_note"], order_by="creation desc", limit=1)
        if old:
            store(account, role, CONFIRMED, old[0].asked_by, "The holder changed the own sign-in", decided_by=old[0].decided_by, decided_on=old[0].decided_on, decision_note=old[0].decision_note)


def stop(account, why):
    """Somebody else changed how this account signs in. Every approval ends now, with the open sessions, and the owner is asked again."""
    from egid_core.account_sessions import end_sessions_after_commit

    stopped = frappe.get_all(GRANT, {"account": account, "status": CONFIRMED}, pluck="role")
    for role in stopped:
        store(account, role, WAITS, _asker(account) or SITE, why)
    if stopped:
        end_sessions_after_commit(account)
    return stopped


# -- the update, and a new site ------------------------------------------------------------------------------------------
def begin():
    """Once, at the update that brings this rule. The administrators of accounts who are there go on until the owner decides, and this list is closed for good. Nobody else goes on."""
    known = owner_identity.anchor()
    if known["generations"] is None or known.get(SINCE):
        return []
    if frappe.db.count(GRANT):  # the file is new and the approvals are not. Nobody gets anything by that
        _closed()
        return []
    people = frappe.get_all("User", {"enabled": 1, "name": ["not in", ["Administrator", "Guest"]]}, pluck="name", limit=0)
    go_on = sorted(account for account in people if ADMIN in owner_identity.stored_roles(account))
    if not go_on and not frappe.is_setup_complete():
        return []  # a new site: its first administrator comes with the setup. Somebody who administers it already means that it is in use, whether the setup was ever finished or not
    for account in go_on:
        store(account, ADMIN, CONFIRMED, UPDATE, "Was there at the update", decided_by=UPDATE, decided_on=now_datetime(), decision_note="Goes on until the owner decides")
    for account in people:
        for role in sorted(held(account) - {ADMIN}):
            store(account, role, WAITS, UPDATE, "Was there at the update")
    frappe.db.commit()
    _closed()
    return go_on


def _closed():
    owner_identity._keep(lambda data: data.setdefault(SINCE, str(now_datetime())))


def reseal():
    """Once, at the update that reads more of an account. An approval whose seal and signature still hold is sealed in the new form. Any other one waits for the owner.
    It runs to its end before the file says so: what is sealed in the new form already is passed by, and the old form counts nowhere else."""
    known = owner_identity.anchor()
    if known["generations"] is None or known.get(SEALS):
        return []
    done = []
    for name in frappe.get_all(GRANT, {"status": CONFIRMED}, pluck="name", order_by="creation asc", limit=0):
        grant = frappe.get_doc(GRANT, name, for_update=True)
        if bound(grant) and hmac.compare_digest(grant.seal or "", _fingerprint_of_stage_25(grant.account)):
            _sign(grant)
            done.append((grant.account, grant.role))
    frappe.db.commit()
    owner_identity._keep(lambda data: data.setdefault(SEALS, str(now_datetime())))
    daily()
    return done


def first_administrator(args):
    """setup_wizard_complete: a new site has nobody who could approve. The first person administers it, and cannot name an owner. That is done on the server."""
    account = frappe._dict(args or {}).get("email")
    known = owner_identity.anchor()
    if not account or known["generations"] is None or known.get(SINCE) or frappe.db.count(GRANT) or ADMIN not in owner_identity.stored_roles(account):
        return
    store(account, ADMIN, CONFIRMED, SITE, "The first administrator of a new site", decided_by=SITE, decided_on=now_datetime(), decision_note="Goes on until the owner decides")
    frappe.db.after_commit.add(_closed)


def without():
    """Accounts whose sensitive roles do nothing now."""
    people = set(frappe.get_all("User", {"enabled": 1, "name": ["not in", ["Administrator", "Guest"]]}, pluck="name", limit=0))
    holders = people & set(frappe.get_all("Has Role", {"parenttype": "User", "role": ["not in", sorted({*ORDINARY, *SEATED, OWNER})]}, pluck="parent", distinct=True, limit=0))
    return {account: sorted(left) for account in sorted(holders) if (left := held(account) - approved_now(account))}


def report(go_on, sealed=()):
    """After a migration."""
    if sealed:
        print(f"EGID: approvals that still hold and were sealed anew, once: {len(sealed)}")
    if go_on:
        print(f"EGID: administrators of accounts who go on until the owner decides: {', '.join(go_on)}. This list is closed now.")
    if left := without():
        print(f"EGID: sensitive roles that do nothing until the owner approves them: {sum(map(len, left.values()))}. See docs/security/ROLE_GRANTS.md")
        for account, roles in left.items():
            print(f"  {account}: {', '.join(roles)}")


def daily():
    """A sign-in that was changed past every page ends the approval by itself. Here the open sessions end and the owner is asked again, so that it does not pass in silence.
    Without an owner nobody could answer, and the recovery on the server still has to know who was approved.
    What could not be read is no change. Such an account stays as it is, its roles do nothing for as long as that lasts, and the next day asks again."""
    if not owner_identity.owner():
        return
    from egid_core.account_sessions import end_sessions_after_commit

    for account in frappe.get_all(GRANT, {"status": CONFIRMED}, pluck="account", distinct=True, limit=0):
        state, right = standing(account)
        if state == SOUND:
            continue
        if state == UNREAD:
            frappe.log_error(title="The approvals of an account could not be read", reference_doctype="User", reference_name=account)
            continue
        lost = set(frappe.get_all(GRANT, {"account": account, "status": CONFIRMED}, pluck="role")) - right
        if lost:
            end_sessions_after_commit(account)
        for role in lost:
            if role in held(account):
                store(account, role, WAITS, SITE, "The account changed since it was approved")
            else:
                close(account, role, WITHDRAWN, "The role is not in the account any more")
