"""Who is the owner: exactly one account, named on the server, and not whoever holds the role EGID Owner.

Two things have to agree. Neither can be made in the database:
  - The file egid_identity.json of the site names the owner's account, and for each account the lowest generation of confirmations that still counts.
    Only the command egid-owner-recovery names another owner. Every confirmation that ends raises the generation, so an old row that is put back stays dead.
  - The EGID Money Seat of the account is signed with the key of the site, over its status, its generation and the state of the account.
What follows from it:
  1. In a request or a job, `frappe.get_roles` names EGID Owner only for that account, with an unbroken seat, in a session that was opened with its password.
     Every list, record, report, export, file and function asks there, so this holds for all of them. Anybody else with the role holds nothing by it.
  2. Nobody gives the role over the interface, takes it from the owner, or changes how the owner signs in.
Whoever works in the server console holds the site anyway and is outside rule 1.
"""
import errno
import hmac
import json
import os
import sys
import time
from contextlib import contextmanager
from functools import wraps

import frappe
from frappe import _
from frappe.utils import cint, get_datetime

from egid_core.security import UNCONFIRMED, recorded

OWNER = "EGID Owner"
REPLACED = "Replaced by a newer one"
FILE = "egid_identity.json"
AGAIN, AGAIN_SECONDS = "egid_password_again", 300
PROOF = "egid_by_password"  # on a job: a signed note that it was queued from a session that was opened with the password
# How a person signs in, gets back in, or is kept out.
SIGN_IN = ("email", "username", "mobile_no", "phone", "api_key", "reset_password_key", "login_after", "login_before", "restrict_ip", "bypass_restrict_ip_check_if_2fa_enabled")
SECRETS = {"new_password", "api_key", "api_secret"}
# What a session of the owner may still do that was not opened with the password.
OPEN_STEPS = {"logout", "login", "web_logout", "frappe.auth.get_logged_user", "frappe.core.doctype.user.user.update_password", "frappe.core.doctype.user.user.test_password_strength", "frappe.realtime.get_user_info"}
OPEN_PAGES = ("/login", "/update-password")


# -- the file on the server ------------------------------------------------------------------------------------------
def anchor():
    """A file that is missing or damaged names nobody: then no confirmation counts, for anybody."""
    known = getattr(frappe.local, "egid_anchor", None)
    if known is None:
        try:
            known = _read()
        except (OSError, ValueError):
            known = {"owner": None, "generations": None}
        if stands_in := getattr(frappe.local, "egid_as_if", None):
            known["owner"] = stands_in[0]
        frappe.local.egid_anchor = known
    return known


def _read():
    with open(frappe.get_site_path(FILE), encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict) or not isinstance(data.get("generations"), dict) or "owner" not in data:
        raise ValueError(FILE)
    return data


def _keep(change):
    """One writer at a time, and never half a file."""
    from frappe.utils.synchronization import filelock

    path = frappe.get_site_path(FILE)
    with filelock("egid_identity"):
        try:
            data = _read()
        except FileNotFoundError:
            data = {"owner": None, "generations": {}}
        change(data)
        fresh = f"{path}.{os.getpid()}"
        with open(os.open(fresh, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as file:
            json.dump(data, file, indent=1, sort_keys=True)
            file.flush()
            os.fsync(file.fileno())
        try:
            os.replace(fresh, path)
            _keep_name(path)
        finally:
            forget()  # also when it failed: the next question reads what really stands there


def _keep_name(path):
    """The new name of a file is kept by its folder. Linux writes that down only when it is asked to.
    A file system that cannot do this for a folder says so (EINVAL, ENOTSUP), and then the name is as safe as that file system makes it. Every other error is a failure of the step."""
    folder = os.open(os.path.dirname(os.path.abspath(path)), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(folder)
    except OSError as error:
        if error.errno not in (errno.EINVAL, errno.ENOTSUP):
            raise
    finally:
        os.close(folder)


def forget():
    """What this request knew about the owner."""
    frappe.local.egid_anchor = frappe.local.egid_owners = frappe.local.egid_known_until = frappe.local.egid_readers = frappe.local.egid_roles = frappe.local.egid_steps = None


def ensure_file():
    """A new site begins without an owner. Where confirmations were signed and the file is gone, all of them have to be given again."""
    if os.path.exists(frappe.get_site_path(FILE)):
        return
    from egid_core.money_seats import SEAT

    signed = frappe.db.sql(f"select account, max(generation) from `tab{SEAT}` where ifnull(binding, '') != '' group by account")
    ends = {account: cint(last) + 1 for account, last in signed}
    if frappe.db.table_exists("EGID Role Grant"):
        ends |= {f"role|{account}|{role}": cint(last) + 1 for account, role, last in frappe.db.sql("select account, role, max(generation) from `tabEGID Role Grant` group by account, role")}
    _keep(lambda data: data["generations"].update(ends))


def mended():
    """For egid-owner-recovery: a damaged file is put aside, never deleted, and a missing or damaged one begins anew. Every confirmation from before has to be given again."""
    if anchor()["generations"] is not None:
        return False
    path = frappe.get_site_path(FILE)
    if os.path.exists(path):
        os.replace(path, f"{path}.damaged-{int(time.time())}")
        _keep_name(path)
    ensure_file()
    forget()
    return True


def set_owner(account):
    """For egid-owner-recovery, after its work is stored. The confirmations of the owner before end here, whatever stands in the database."""
    if live():
        frappe.throw(_("This runs on the server only."), frappe.PermissionError)
    last = {name: _last(name) for name in {account, anchor()["owner"]} - {None}}

    def change(data):
        before, data["owner"] = data["owner"], account
        if before and before != account:
            _raise(data, before, last.get(before, 0) + 1)
    _keep(change)


@contextmanager
def as_if(owner):
    """In this process only: the steps of a recovery see the owner that will stand in the file once their work is stored."""
    frappe.local.egid_as_if = (owner,)
    forget()
    try:
        yield
    finally:
        frappe.local.egid_as_if = None
        forget()


# -- the signature of a confirmation -----------------------------------------------------------------------------------
def _raise(data, account, generation):
    data["generations"][account] = max(cint(data["generations"].get(account)), cint(generation))


def _last(account):
    """The highest generation that anybody has seen for this account."""
    from egid_core.money_seats import SEAT

    stored = frappe.db.sql(f"select max(generation) from `tab{SEAT}` where account = %s", account)[0][0]
    return max(cint(stored), cint((anchor()["generations"] or {}).get(account)))


def signature(seat):
    from egid_core.money_seats import _keyed

    return _keyed("binding", "Confirmed", cint(seat.generation), seat.name, seat.account, seat.roles or "", seat.seal or "", seat.decided_by or "", str(get_datetime(seat.decided_on)) if seat.decided_on else "")


def signed(seat):
    """For a seat that is being confirmed: a new generation. The ones before it end as soon as this is stored."""
    seat.generation = _last(seat.account) + 1
    _raise_when_stored(seat.account, seat.generation)
    return {"generation": seat.generation, "binding": signature(seat)}


def ended(account):
    """No confirmation given so far counts any more. Raised after the work is stored: work that is taken back ends nothing."""
    _raise_when_stored(account, _last(account) + 1)


def _raise_when_stored(account, generation):
    if anchor()["generations"] is not None:
        frappe.db.after_commit.add(lambda: _raise_surely(account, generation))


def _raise_surely(account, generation):
    """The step is stored, so what it ended must end. If the file cannot be written, the older confirmations lose their signature in the database, and the account needs a new one."""
    for turn in range(3):
        try:
            return _keep(lambda data: _raise(data, account, generation))
        except Exception as error:
            problem = error
            time.sleep(0.1 * turn)
    from egid_core.money_seats import SEAT

    if account.startswith("role|"):
        from egid_core.role_grants import file_failed

        file_failed(account, generation)
    frappe.db.sql(f"update `tab{SEAT}` set binding = '' where account = %s and generation < %s", (account, generation))
    frappe.db.commit()  # first of all it has ended. The line in the log comes after it, and cannot hold it up
    try:
        from egid_core import governance

        for name in frappe.get_all(SEAT, {"account": account, "generation": ["<", generation], "status": "Confirmed"}, pluck="name"):
            governance._write(frappe.get_doc(SEAT, name), "State changed", {"binding": ["signed", "ended, the owner file could not be written"]})
        frappe.db.commit()
    except Exception:
        frappe.db.rollback()
    frappe.log_error(title="The owner file could not be written", message=f"{type(problem).__name__}: {problem}\n{account}: the confirmations before number {generation} ended in the database", defer_insert=True)


def bound(seat):
    """Somebody confirmed exactly this seat, and nothing ended it since. A row that was written, copied, put back or switched to Confirmed in the database fails."""
    known = anchor()
    return (seat.status == "Confirmed" and known["generations"] is not None and cint(seat.generation) >= max(cint(known["generations"].get(seat.account)), 1)
            and hmac.compare_digest(seat.binding or "", signature(seat)) and (OWNER not in (seat.roles or "").split(", ") or seat.account == known["owner"]))


# -- the one owner -----------------------------------------------------------------------------------------------------
def owner():
    return anchor()["owner"]


def as_stored(account):
    """MariaDB takes other capitals, accents and a space at the end for the same name. The account that it finds is the one that counts."""
    found = frappe.db.sql("select name from tabUser where name = %s", account)
    return found[0][0] if found else account


def owner_account(account):
    """Whom the guards below protect. The owner stays protected while the own seat is broken: otherwise whoever breaks it could take the role in the next step.
    Without the file nobody can be told apart, so everybody with the role is protected, and nobody can use it."""
    if anchor()["generations"] is None:
        return OWNER in stored_roles(account)
    return bool(account and owner()) and (account == owner() or as_stored(account) == owner())


def owner_ready():
    """The owner can decide right now."""
    from egid_core.money_seats import confirmed, held_roles
    from egid_core.security import has_conflicted_egid_roles

    account = owner()
    roles = held_roles(account) if account else []
    return (OWNER in roles and not has_conflicted_egid_roles(roles) and frappe.db.get_value("User", account, ["enabled", "user_type"]) == (1, "System User") and confirmed(account))


def others_with_the_role():
    """They get nothing by it. Listed, because the role should not stand there."""
    return sorted(set(frappe.get_all("Has Role", {"role": OWNER, "parenttype": "User"}, pluck="parent")) - {owner(), "Administrator"})


def _waiting():
    from egid_core.money_seats import SEAT

    return [seat for seat in frappe.get_all(SEAT, {"status": "Confirmed"}, "*", order_by="creation asc", limit=0) if not bound(seat)]


def candidates():
    """Confirmations from before this version, or from another place. Listed and never taken over by themselves: a row in the table proves nothing."""
    from egid_core.governance import LOG
    from egid_core.log_seal import sealed
    from egid_core.money_seats import SEAT, fingerprint

    found, seals = [], {}
    for seat in _waiting():
        trace = frappe.get_all(LOG, {"record_type": SEAT, "record_name": seat.name, "changes": ["like", "%Confirmed%"]}, ["name", "user", "logged_at", "creation"], order_by="creation asc", limit=0)
        found.append({"seat": seat.name, "account": seat.account, "roles": seat.roles, "confirmed_by": seat.decided_by, "confirmed_on": str(seat.decided_on or ""), "account_unchanged_since": seat.seal == fingerprint(seat.account),
                      "in_the_governance_log": [{"entry": row.name, "by": row.user, "at": str(row.logged_at), "under_an_unbroken_seal": sealed(row.creation, seals)} for row in trace]})
    return found


def report_candidates():
    """After a migration. Nothing is confirmed here."""
    waiting = _waiting()
    print(f"EGID owner on this site: {'named on the server' if owner() else 'none'}. Confirmations that wait for whoever holds the server: {len(waiting)}")
    if waiting or not owner():
        print("  Nobody is confirmed by a migration. Look: bench --site <site> egid-owner-recovery candidates    See docs/security/OWNER_RECOVERY.md")
    from egid_core.finance_readers import SEATED
    from egid_core.money_seats import confirmed

    holders = set(frappe.get_all("Has Role", {"role": ["in", list(SEATED)], "parenttype": "User"}, pluck="parent")) & set(frappe.get_all("User", {"enabled": 1}, pluck="name")) - {"Administrator"}
    if without := [account for account in holders if not confirmed(account)]:
        print(f"  People of finance and audit who read no money until the owner confirms them: {len(without)}. See docs/security/MONEY_SEATS.md")


def daily():
    """The owner's own reports and work stop while the confirmation is broken. That is said every day until it is mended, and never passes in silence."""
    from egid_core.notices import _staff
    from egid_core.reminders import _remind

    account = owner()
    if account and not owner_ready() and frappe.db.exists("User", account):
        waiting = frappe.db.count("Auto Email Report", {"user": account, "enabled": 1})
        _remind(frappe._dict(doctype="User", name=account), {account, *_staff("System Manager", "EGID Read Only Auditor")},
                "The owner's account is not confirmed, or it changed since. Its {0} scheduled reports are not sent. Whoever holds the server follows the written recovery. {1}", waiting, frappe.utils.nowdate())


# -- rule 1: what the role is worth --------------------------------------------------------------------------------
def live():
    return bool(getattr(frappe.local, "request", None) or getattr(frappe.local, "job", None))


def by_password():
    """The person of this request signed in with the password. For a job: the person who queued it had."""
    from egid_core.money_seats import signed_in_with_password

    if getattr(frappe.local, "request", None):
        current = getattr(frappe.local, "session_obj", None)
        return bool(current and current.user == frappe.session.user and not frappe.get_request_header("Authorization") and signed_in_with_password())
    from rq import get_current_job

    from egid_core.account_sessions import ORIGIN

    job = get_current_job()
    if not job:
        return False
    if not job.meta.get(ORIGIN):
        return frappe.local.job.user == "Administrator"
    note = job.meta.get(PROOF)
    return job.meta[ORIGIN] == frappe.session.user and isinstance(note, str) and hmac.compare_digest(note, _note(frappe.session.user))


def _scheduler():
    """A job that nobody asked for in a request. Whatever a person queues carries the name of that person."""
    from rq import get_current_job

    from egid_core.account_sessions import ORIGIN

    job = None if getattr(frappe.local, "request", None) else get_current_job()
    return bool(job and not job.meta.get(ORIGIN) and frappe.local.job.user == frappe.session.user == "Administrator")


def _note(account):
    from egid_core.money_seats import _keyed

    return _keyed("job by password", account, cint((anchor()["generations"] or {}).get(account)))


def job_note(account):
    """Goes along with a job that this request or job queues. Signed, and of this generation: it ends with the confirmation."""
    return {PROOF: _note(account)} if by_password() and frappe.session.user == account else {}


def recognised(account):
    """The one owner, confirmed and unbroken, who is the person of this request or job and signed in with the password. The rights of the owner work in the
    owner's own session only. The scheduler, which has no person behind it, makes the owner's own reports. Kept for this request only, for a few seconds so that a long job notices when it ends, and without the part that depends on the session.
    Whatever goes wrong here means no."""
    from egid_core.money_seats import confirmed

    try:
        if getattr(frappe.local, "egid_known_until", None) is None or frappe.local.egid_known_until < time.monotonic():
            forget()
            frappe.local.egid_known_until = time.monotonic() + 5
        known = getattr(frappe.local, "egid_owners", None)
        if known is None:
            known = frappe.local.egid_owners = {}
        if account not in known:
            known[account] = account == owner() and confirmed(account)
        return known[account] and (by_password() if account == frappe.session.user else _scheduler())
    except Exception:
        frappe.logger("egid_security").exception("the owner could not be recognised")
        return False


def _instead(module, name, make):
    """Puts a function in the place of Frappe's own, also where other modules took it by name before. Later imports find the new one."""
    old = getattr(module, name)
    if getattr(old, "egid", None):
        return
    new = wraps(old)(make(old))
    new.egid = old
    for other in list(sys.modules.values()):
        for key, value in list(vars(other).items()) if hasattr(other, "__dict__") else ():
            if value is old:
                setattr(other, key, new)
    if getattr(module, name) is not new:
        raise RuntimeError(f"{module.__name__}.{name} was not replaced")


def _gets_a_task(account):
    """Somebody else makes a task for the owner who stands now. This answers a question about the owner, and never one about whoever is signed in."""
    return bool(getattr(frappe.local, "egid_task", None)) and account != frappe.session.user and account == owner() and owner_ready()


def install():
    """`frappe.get_roles` is where Frappe, ERPNext, CRM and this application ask what somebody is. The others below look for the people of a role, to write to them.
    Loaded before every request and job. If this fails, the module that calls it does not load, and no request is served."""
    import frappe.core.doctype.file.file as files
    import frappe.core.doctype.prepared_report.prepared_report as stored
    import frappe.core.doctype.role.role as role
    import frappe.desk.form.assign_to as assign_to
    import frappe.desk.page.setup_wizard.setup_wizard as wizard
    import frappe.permissions as permissions
    import frappe.utils.user as people

    from egid_core.finance_readers import SEATED, file_has_permission, kind_has_permission, none_is_no_error, seated, without_a_seat
    from egid_core.role_grants import ADMIN, ORDINARY, approved, sensitive, without_approval

    def roles_of(held):
        def get_roles(user=None, with_standard=True):
            roles = held(user, with_standard)
            account = user or frappe.session.user
            if account != "Administrator" and live():
                roles = without_a_seat(roles, account)
                roles = without_approval(roles, account)
            if OWNER not in roles or account == "Administrator" or not live() or recognised(account) or _gets_a_task(account):
                return roles
            # The other name grants nothing and still counts as a role that excludes others. A new list: the one above may be shared.
            return [UNCONFIRMED if role == OWNER else role for role in roles]
        return get_roles

    def only_the_owner(field):
        def make(search):
            def people_of(role, *args, **kwargs):
                found = search(role, *args, **kwargs)
                if (role in SEATED or sensitive(role)) and found and live():
                    wanted = args[0] if field and args else kwargs.get("field", field)
                    known = dict(frappe.get_all("User", {"name": ["in", frappe.get_all("Has Role", {"role": role, "parenttype": "User"}, pluck="parent")]}, ["name", wanted or "name"], as_list=True, limit=0))
                    out = {value for name, value in known.items() if not (seated(name) if role in SEATED else role in approved(name))}
                    return [value for value in found if value not in out]
                if role != OWNER:
                    return found
                wanted = args[0] if field and args else kwargs.get("field", field)
                name = owner() and (frappe.db.get_value("User", owner(), wanted) if wanted else owner())
                return [value for value in found if value == name]
            return people_of
        return make

    def task(add):
        """Frappe asks whether the one who gets a task may read the record. If not, it shares the record, or refuses where sharing is switched off. In somebody else's
        session the owner seems to have no rights. So while a task is made, the question about the owner gets the true answer. The sender's own rights are asked as before."""
        def _add(*args, **kwargs):
            before, frappe.local.egid_task = getattr(frappe.local, "egid_task", None), True
            frappe.local.role_permissions = {}  # what Frappe remembers for this request was answered the other way
            try:
                return add(*args, **kwargs)
            finally:
                frappe.local.egid_task = before
                frappe.local.role_permissions = {}
        return _add

    def first_person(roles):
        """Frappe gives the first person of a new site every role there is. That one administers the site. The others are sensitive or about money and need the owner, so they are given afterwards."""
        def _get_default_roles():
            return {role for role in roles() if role in ORDINARY and not role.startswith("EGID ") or role == ADMIN}
        return _get_default_roles

    _instead(assign_to, "_add", task)
    _instead(wizard, "_get_default_roles", first_person)
    _instead(permissions, "get_roles", roles_of)
    _instead(permissions, "has_permission", kind_has_permission)
    _instead(files, "has_permission", file_has_permission)
    _instead(stored, "get_permission_query_condition", none_is_no_error)
    _instead(people, "get_users_with_role", only_the_owner(None))
    _instead(role, "get_users", only_the_owner(None))
    _instead(role, "get_info_based_on_role", only_the_owner("email"))


def administrator_is_shut():
    """`Administrator` is the account of Frappe itself. It passes every rule of Frappe, so it belongs to the server and not to a person at a browser.
    It opens only on a new site, before the setup is done and before anybody is the owner."""
    return bool(owner() or anchor()["generations"] or frappe.is_setup_complete() or frappe.db.exists("Has Role", {"role": OWNER, "parenttype": "User", "parent": ["!=", "Administrator"]}))


def administrator_signs_in(login_manager):
    """Before the session is made, whatever way of signing in was used."""
    if _is_administrator(login_manager.user) and administrator_is_shut():
        _no_administrator("somebody signed in as Administrator")


def administrator_asks():
    """Before every request does anything: Frappe asks here for each session, and for each key or token that it has accepted. A session from before this version ends here too. Jobs, the scheduler and the server are no request."""
    if not _is_administrator(frappe.session.user) or not administrator_is_shut():
        return
    if not frappe.flags.read_only:
        from egid_core.account_sessions import end_sessions

        end_sessions("Administrator")  # with the live connections, and those opened from it in another name
        if not frappe.get_request_header("Authorization"):
            frappe.local.login_manager.clear_cookies()
    _no_administrator("a session or key of Administrator was used")


def _is_administrator(user):
    if user in (None, "", "Guest") or "@" in user:  # every other account is an address
        return False
    return user == "Administrator" or as_stored(user) == "Administrator"


def _no_administrator(why):
    try:
        _refuse("administrator", why, "Administrator", _("The account Administrator belongs to the server and is not used here. Sign in with your own account."))
    finally:
        frappe.set_user("Guest")


def password_only():
    """Before a request: an account with the role works in a session that was opened with its password, or not at all. What Frappe keeps for each person
    (menus, allowed pages) is therefore never built once with and once without the role."""
    account = frappe.session.user
    if account in ("Guest", "Administrator") or OWNER not in stored_roles(account) or by_password():
        return
    path = frappe.local.request.path
    if path.startswith(OPEN_PAGES) or (frappe.form_dict.get("cmd") or path.removeprefix("/api/method/").strip("/")) in OPEN_STEPS:
        return
    _refuse("owner_session", "a session or key of the owner's role that was not opened with the password", account, _("Sign out, and sign in with your password. This account is not used over a link, a key or another service."))


# -- the owner enters the password again ---------------------------------------------------------------------------
def prove_again():
    frappe.local.session_obj.data.data[AGAIN] = int(time.time())
    frappe.local.session_obj.update(force=True)


def proved_again():
    current = getattr(frappe.local, "session_obj", None)
    return bool(current and by_password() and time.time() - cint(current.data.data.get(AGAIN)) < AGAIN_SECONDS)


def need_password_again():
    frappe.throw(_("Enter your password again first: open your user page and press Enter My Password Again. It holds for five minutes."), frappe.PermissionError)


# -- rule 2: the account of the owner --------------------------------------------------------------------------------
def _stays():
    frappe.throw(_("This is the owner's account. Nobody takes its role, stops it, or changes how it signs in from here. "
                   "In an emergency, whoever holds the server follows the written recovery."), frappe.PermissionError)


def _not_given():
    frappe.throw(_("The role of the owner is not given here. There is one owner, and only whoever holds the server names another one."), frappe.PermissionError)


def _ends(before, after):
    """The role goes, or a role comes beside it that excludes it."""
    from egid_core.security import has_conflicted_egid_roles

    return OWNER in before and (OWNER not in after or has_conflicted_egid_roles(after) and not has_conflicted_egid_roles(before))


def stored_roles(account):
    return {row[0] for row in frappe.db.sql("select role from `tabHas Role` where parent = %s and parenttype = 'User'", account)}


def profile_roles(profiles):
    return set(frappe.get_all("Has Role", {"parenttype": "Role Profile", "parent": ["in", list(profiles) or [""]]}, pluck="role"))


@recorded
def owner_kept(doc, method=None, *args):
    """User, its tables, and Role Profile. Before anything is written: a bulk action goes on after a refusal and stores what is there.
    before_validate sees a new password, and comes before Frappe ends the sessions of a stopped account. validate sees the roles that a profile or a kind of user puts in."""
    gone = method in ("on_trash", "before_rename")
    if doc.doctype == "User":
        before = doc.get_doc_before_save()
        if not gone and live() and OWNER in {row.role for row in doc.roles} and OWNER not in stored_roles(doc.name):
            _not_given()  # not to the account of the owner either: whoever lost it gets it back on the server
        if owner_account(doc.name):
            if gone or before and _role_ends(doc, before):
                _stays()
            if before and (fields := changed_sign_in(doc, before)):
                _own_change(doc, fields)
    elif doc.doctype == "Role Profile":
        roles = {row.role for row in doc.roles}
        _profile_kept(doc.name, roles)
        if live() and OWNER in roles and OWNER not in profile_roles([doc.name]):
            _not_given()
    else:
        _row_kept(doc, method == "on_trash")


def _role_ends(doc, before):
    return (_ends({row.role for row in before.roles}, {row.role for row in doc.roles}) or bool(cint(before.enabled) and not cint(doc.enabled))
            or before.user_type == "System User" != doc.user_type)


def changed_sign_in(doc, before):
    """Names only."""
    secret = lambda field: doc.get(field) and not doc.is_dummy_password(doc.get(field))
    other = lambda field: str(doc.get(field) or "") != str(before.get(field) or "")
    doors = lambda record: sorted((row.provider or "", row.userid or "", row.username or "") for row in record.get("social_logins") or [] if row.provider != "frappe")
    changed = [field for field in SIGN_IN if other(field)] + [field for field in ("new_password", "api_secret") if secret(field)]
    return changed + (["social_logins"] if doors(doc) != doors(before) else [])


@contextmanager
def opened_by_link(account):
    """Frappe's own page for a forgotten password: whoever has the link of this account sets its password, and nothing else."""
    frappe.local.egid_by_link = account
    try:
        yield
    finally:
        frappe.local.egid_by_link = None


def _own_change(doc, fields):
    if getattr(frappe.local, "egid_by_link", None) == doc.name and {"reset_password_key", "new_password"}.issuperset(fields) and not doc.reset_password_key:
        return
    if doc.name != frappe.session.user or not by_password() or "email" in fields:  # the address is the name of the account in Frappe, so another one is another account
        _stays()
    if not proved_again():
        need_password_again()
    from egid_core.money_seats import confirmed

    if doc.flags.egid_owner_held is None:
        doc.flags.egid_owner_held = confirmed(doc.name)
    doc.flags.egid_owner_fields = sorted({*fields, *(doc.flags.egid_owner_fields or [])})  # Frappe takes the new password out of the record on the way


def owner_changed(doc, method=None):
    """User on_update: what an owner changed in the own account is on record, the seat goes on, and every session opens anew."""
    before = doc.get_doc_before_save()
    if not before or not owner_account(doc.name):
        return
    fields = doc.flags.egid_owner_fields
    if not fields:
        return
    record_change(doc, {field: _shown(before.get(field), doc.get(field), field) for field in fields})
    if doc.flags.egid_owner_held and not {"api_key", "api_secret"}.intersection(fields):
        from egid_core.money_seats import store

        store(doc.name, "Confirmed", decided_by=doc.name, decided_on=frappe.utils.now_datetime(), decision_note="The holder changed the own sign-in and knew the password")
    else:
        ended(doc.name)
    from egid_core.account_sessions import end_sessions_after_commit

    end_sessions_after_commit(doc.name)


def record_change(doc, changes):
    from egid_core.governance import _write

    _write(doc, "State changed", changes)


def _shown(before, after, field):
    """Never a secret, and of an address or a number only enough to recognise it."""
    if field in ("new_password", "api_key", "api_secret", "reset_password_key", "social_logins"):
        return ["kept secret", "changed"]
    if field in ("email", "username", "mobile_no", "phone"):
        part = lambda value: value and f"{str(value)[:2]}…{str(value)[-4:]}"
        return [part(before), part(after)]
    return [before, after]


def _profile_kept(profile, roles):
    """What the owners who use this profile would hold afterwards. Frappe neither renames a profile nor deletes one that somebody uses."""
    for person in set(frappe.get_all("User Role Profile", {"role_profile": profile, "parenttype": "User"}, pluck="parent")):
        others = set(frappe.get_all("User Role Profile", {"parent": person, "parenttype": "User", "role_profile": ["!=", profile]}, pluck="role_profile"))
        if owner_account(person) and _ends(stored_roles(person), profile_roles(others) | roles):
            _stays()


@recorded
def domains_kept(doc, method=None):
    """Domain Settings validate. Frappe takes the roles of a branch that is not switched on from every account, in the table itself, past every guard above."""
    from egid_core.security import INTERNAL_ACTOR_ROLES

    for branch in frappe.get_hooks("domains") or {}:
        if INTERNAL_ACTOR_ROLES.intersection(frappe.get_domain_data(branch).get("restricted_roles") or []):
            frappe.throw(_("A branch of business on this site would switch off roles of EGID. That changes with a reviewed version of the application."), frappe.PermissionError)


def _row_kept(doc, gone):
    """One line of a table, saved or deleted without its account."""
    before = doc.get_doc_before_save()
    others = lambda field, parent, kind: set(frappe.get_all(doc.doctype, {"parent": parent, "parenttype": kind, "name": ["!=", doc.name or ""]}, pluck=field))
    for parent, kind in {(row.parent, row.parenttype) for row in (doc, before) if row and row.parent}:
        stays = not gone and (doc.parent, doc.parenttype) == (parent, kind)
        if doc.doctype == "Has Role" and kind in ("User", "Role Profile"):
            after = others("role", parent, kind) | ({doc.role} if stays else set())
            if kind == "Role Profile":
                _profile_kept(parent, after)
            elif owner_account(parent) and _ends(stored_roles(parent), after):
                _stays()
            if live() and stays and doc.role == OWNER and OWNER not in (stored_roles(parent) if kind == "User" else profile_roles([parent])):
                _not_given()
        elif doc.doctype == "User Role Profile" and kind == "User":
            profiles = others("role_profile", parent, kind) | ({doc.role_profile} if stays else set())
            held = stored_roles(parent)
            if owner_account(parent) and _ends(held, profile_roles(profiles) if profiles else held):
                _stays()
            if live() and stays and OWNER in profile_roles([doc.role_profile]) and OWNER not in held:
                _not_given()
        elif doc.doctype == "User Social Login" and owner_account(parent):
            _stays()


def _refuse(rule, why, account, message):
    from egid_core.security import record_refusal

    record_refusal(rule, why, frappe._dict(doctype="User", name=account))
    frappe.throw(message, frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def impersonate(user: str, reason: str):
    """In place of Frappe's own. Nobody acts as an owner, not even to help: what an owner does on the own account is not refused."""
    from frappe.core.doctype.user.user import impersonate as frappe_impersonate

    if owner_account(user) or OWNER in stored_roles(user):
        _refuse("owner_impersonated", "somebody wanted to act as an owner", user, _("Nobody acts as an owner. Ask the owner to do this step."))
    from egid_core.role_grants import approved_now

    if approved_now(user) - approved_now(frappe.session.user):
        _refuse("role_grant", "somebody wanted to act as a person with an approved role that they do not have", user, _("This person has a role that the owner approved for them alone. Ask them to do this step."))
    return frappe_impersonate(user=user, reason=reason)


def two_step_kept(account):
    """The second step of the owner: changed by the owner, after the password. For a lost phone without recovery codes there is the written recovery."""
    if not live() or not owner_account(account):
        return
    if account != frappe.session.user:
        _refuse("owner_kept", "somebody wanted to take the second sign-in step from the owner", account,
                _("Only the owner changes the own second sign-in step. For a lost phone, whoever holds the server follows the written recovery."))
    if not proved_again():
        need_password_again()


@frappe.whitelist()
def reset_otp_secret(user: str):
    """In place of Frappe's own."""
    from frappe.twofactor import reset_otp_secret as frappe_reset

    from egid_core.role_grants import stop

    two_step_kept(user)
    answer = frappe_reset(user)
    if user != frappe.session.user or not by_password():
        stop(user, "The second sign-in step was taken away by somebody else")
    return answer
