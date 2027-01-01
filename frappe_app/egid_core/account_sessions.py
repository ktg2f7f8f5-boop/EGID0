"""Ends the open sessions of an account that is stopped, and refuses every request that still uses one.

Frappe checks that an account is enabled only at sign-in, so an open session outlives the account.
  1. session_permits.py: the database itself ends the sessions of an account in the same transaction that stops it.
  2. Every request is checked against the stored session and its permits, not against the cache.
  3. Every write of a signed-in person is checked again in its own transaction, just before it is stored. The accounts stay
     locked until then: a stop comes first and the write is refused, or the write comes first and the stop waits for it.
  4. Live-updates connections close at once when EGID ends a session, and within seconds when the database did
     (realtime/handlers.js beside this package).
"""
import base64
import json
import time
from contextlib import suppress
from datetime import timezone

import frappe
import redis
from frappe import _
from frappe.sessions import delete_session
from frappe.utils import cint
from frappe.utils.password import decrypt
from rq import Queue, get_current_job
from werkzeug.exceptions import HTTPException

from egid_core import conflicts, export_rights, owner_identity, role_grants
from egid_core import session_permits as permits

# A page may still open as a visitor. These answer with data, so an ended session gets a refusal.
# Frappe answers this one also for an account that may only sign in from some addresses.
LIVE_ACCOUNT_PATH = "/api/method/frappe.realtime.get_user_info"
DATA_PATHS = ("/api", "/private", "/backups")
ORIGIN = "egid_origin"
READING = ("GET", "HEAD", "OPTIONS")


class AccessEnded(HTTPException):
    """Refuses a write at the moment it would be stored. Frappe has built its answer by then, so this one brings its own."""

    def __init__(self, code, kind, message):
        super().__init__(message)
        self.code, self.kind = code, kind

    def get_response(self, *args, **kwargs):
        from werkzeug.wrappers import Response

        from egid_core.http_headers import apply

        response = Response(json.dumps({"exc_type": self.kind, "_server_messages": json.dumps([json.dumps({"message": self.description})])}),
                            status=self.code, mimetype="application/json")
        apply(response, frappe.local.request)
        return response


def _delete(rows, inside_other_work):
    """Delete each session. One that meets a database lock is tried again, and does not keep the others open."""
    for _attempt in range(3):
        left = []
        for row in rows:
            try:
                delete_session(sid_hash=row.sid, user=row.user, reason="Account access ended")
            except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
                if inside_other_work:
                    raise  # trying again would silently drop what the caller wrote before
                frappe.db.rollback()
                left.append(row)
        if not left:
            return
        rows = left
    frappe.log_error(title="Sessions of a stopped account are still stored", message=f"{len(rows)} left", defer_insert=True)


def end_sessions(user=None, known=()):
    """End every session of the account, those opened from it as another user, and all that the database has already ended.
    `known`: sessions that were found before and have no permit any more.

    Frappe commits when it deletes a session, so call this between transactions."""
    rows = list({row.sid: row for row in (*known, *permits.sessions_to_end(user))}.values())
    hashes = [row.sid for row in rows]
    access = getattr(frappe.local, "egid_access", None)
    if access and access.sid in hashes:
        frappe.local.egid_access = None  # this request ends its own session, so it may finish
    inside_other_work = bool(frappe.db.transaction_writes)
    permits.forget(hashes)  # first, so a write that is still running stops as well
    if hashes and not inside_other_work:
        frappe.db.commit()
    _delete(rows, inside_other_work)
    if user or hashes:
        _close_live_connections(user, hashes)
    return len(rows)


def _close_live_connections(user, hashes):
    from frappe.utils.background_jobs import get_redis_connection_without_auth

    # Without Redis there are no live updates either. The live-updates server also asks by itself.
    with suppress(redis.exceptions.ConnectionError):
        get_redis_connection_without_auth().publish(
            "egid_sessions_ended", json.dumps({"namespace": frappe.local.site, "user": user, "sessions": hashes}))


def clear_ended_sessions():
    """Every five minutes: delete what the database has ended. It can no longer be used, this only tidies up."""
    end_sessions()
    permits.forget_signed_out()


def end_sessions_after_commit(user):
    """The sessions lose their right to go on in the same step that decides it: stored together, or undone together. Behind the commit only the tidying is left.

    The session that takes this step still finishes it, and ends behind the commit."""
    access = getattr(frappe.local, "egid_access", None)
    rows = [row for row in permits.sessions_of(user) if not access or row.sid != access.sid]
    permits.forget([row.sid for row in rows])
    frappe.db.after_commit.add(lambda: _end_surely(user, rows))


def _end_surely(user, rows):
    """Nobody waits for an answer behind a commit, so meeting somebody else must not keep a session. Ending it once more changes nothing."""
    for turn in range(5):
        try:
            return end_sessions(user, rows)
        except (frappe.QueryDeadlockError, frappe.QueryTimeoutError):
            frappe.db.rollback()
            time.sleep(0.05 * 2 ** turn)
    frappe.log_error(title="Sessions of a stopped account are still stored", message=f"{user}, {len(rows)} known", defer_insert=True)


def before_account_enabled(doc, method=None):
    """User validate: a session that is somehow left from before must not work once the account is enabled again.

    It has to go before the account opens. Only when one is left does this commit what the caller did so far."""
    previous = doc.get_doc_before_save()
    if previous and cint(doc.enabled) and not cint(previous.enabled):
        end_sessions(doc.name)


def after_account_change(doc, method=None):
    """User on_update: a disabled account keeps no session."""
    previous = doc.get_doc_before_save()
    if cint(doc.enabled) and doc.name not in ("Administrator", "Guest") and (not previous or not cint(previous.enabled)):
        permits.renew_account_permit(doc.name)
    if not previous:
        return
    stopped = bool(cint(previous.enabled) and not cint(doc.enabled))
    _changed_by_itself(doc.name, stopped, {row.role for row in previous.roles} - {row.role for row in doc.roles})
    if stopped:
        end_sessions_after_commit(doc.name)


def after_account_delete(doc, method=None):
    _changed_by_itself(doc.name, True, set())
    end_sessions_after_commit(doc.name)


def _changed_by_itself(user, stopped, dropped_roles):
    """People may stop their own account or drop their own role. Their request then sees its own change, not somebody else's."""
    access = getattr(frappe.local, "egid_access", None)
    if not access:
        return
    if stopped and user in access.accounts:
        access.own_stop = True
    if user == access.user and access.roles:
        access.roles -= dropped_roles


def after_sign_in(login_manager=None):
    """on_session_creation. A session opened from inside another one also depends on every account behind that one."""
    user, current = frappe.session.user, frappe.local.session_obj
    if user in (None, "", "Guest"):
        return
    access = getattr(frappe.local, "egid_access", None)
    if access:
        _confirm(access)
    permits.grant(current.sid_hash, {user, *(access.accounts if access else ())})
    if user != "Administrator":
        permits.renew_account_permit(user)
    # Frappe has just stored the session by itself. Until this is stored too, the session cannot be used.
    frappe.db.commit()


def _enabled(user):
    return user == "Administrator" or bool(cint(frappe.db.get_value("User", user, "enabled")))


def guard_session():
    """Before every request: the session must still be stored, and no account behind it was stopped since it opened."""
    session = getattr(frappe.local, "session", None)
    current = getattr(frappe.local, "session_obj", None)
    if not getattr(frappe.local, "request", None) or not session or not current or session.user in (None, "", "Guest"):
        return
    rows = permits.read(current.sid_hash)
    if permits.usable(rows, session.user):
        if frappe.local.request.path == LIVE_ACCOUNT_PATH:
            frappe.local.session_obj = None  # the live-updates server asks this by itself, so it is no sign of a person
            return
        _watch_writes(session.user, {row.account for row in rows}, current.sid_hash)
        owner_identity.password_only()
        return
    if rows and not frappe.flags.read_only:
        end_sessions()  # someone stopped the account in the database itself, so the row is still stored
    frappe.cache.hdel("session", current.sid_hash)
    frappe.local.login_manager.clear_cookies()
    frappe.local.login_manager.login_as_guest()
    if frappe.local.request.path.startswith(DATA_PATHS) or frappe.form_dict.get("cmd"):
        frappe.throw(_("Your session has ended. Sign in again."), frappe.SessionExpired)


def guard_token():
    """After Frappe accepts a key or an OAuth token, which it does without checking that the account is enabled."""
    if len((frappe.get_request_header("Authorization") or "").split(" ")) != 2:
        return
    user = frappe.session.user
    if user in ("", "Guest"):
        return
    if _enabled(user):
        permit = None if user == "Administrator" else permits.account_permit(user)
        if not (permit and permit.account) and user != "Administrator" and not frappe.flags.read_only:
            permit = permits.renew_account_permit(user)  # opened again in the database, and a key never signs in
            frappe.db.commit()
        _watch_writes(user, {user})
        frappe.local.egid_access.permits = {user: permit.id} if permit and permit.account else None
        frappe.local.egid_access.key = _presented_key()
        owner_identity.password_only()
        return
    frappe.set_user("Guest")
    raise frappe.AuthenticationError(_("Your session has ended. Sign in again."))


def _presented_key():
    """What this request came with, kept in memory only, to ask again just before its work is stored."""
    kind, value = frappe.get_request_header("Authorization").split(" ")
    if kind.lower() == "bearer":
        return frappe._dict(token=value)
    if kind.lower() not in ("token", "basic"):
        return None
    public, secret = (base64.b64decode(value).decode() if kind.lower() == "basic" else value).split(":")
    source = frappe.get_request_header("Frappe-Authorization-Source") or "User"
    return frappe._dict(source=source, name=frappe.db.get_value(source, {"api_key": public}), public=public, secret=secret)


def _key_holds(key):
    """The key or token was not taken back or replaced since the request began. The locks last until its work is stored."""
    if key.token:
        rows = frappe.db.sql("select status from `tabOAuth Bearer Token` where name = %s lock in share mode", key.token)
        return bool(rows) and rows[0][0] == "Active"
    rows = frappe.db.sql(f"select api_key from `tab{frappe.get_meta(key.source).name}` where name = %s lock in share mode", key.name)
    kept = frappe.db.sql("select password from `__Auth` where doctype = %s and name = %s and fieldname = 'api_secret' lock in share mode", (key.source, key.name))
    return bool(rows and kept) and rows[0][0] == key.public and decrypt(kept[0][0]) == key.secret


def _roles(user, lock=""):
    return {row[0] for row in frappe.db.sql(f"select role from `tabHas Role` where parent = %s and parenttype = 'User' {lock}", user)}


def _watch_writes(user, accounts, sid_hash=None):
    """From here on this request stores nothing without asking again who is behind it."""
    db = frappe.local.db
    if getattr(frappe.local, "egid_access", None) is None and "commit" not in vars(db):
        store = db.commit

        def commit(*args, **kwargs):
            access = getattr(frappe.local, "egid_access", None)
            if access and db.transaction_writes:
                _confirm(access)
            return store(*args, **kwargs)

        db.commit = commit  # on the connection of this request only
    request = getattr(frappe.local, "request", None)
    roles = None if request and request.method in READING else _roles(user)
    frappe.local.egid_access = frappe._dict(user=user, accounts=accounts, sid=sid_hash, roles=roles, own_stop=False)


def _confirm(access):
    """Inside the transaction that is about to be stored. The locks last until it is, so nothing changes in between."""
    open_accounts = permits.hold_accounts(access.accounts)
    if not access.own_stop and (open_accounts != access.accounts or (access.sid and permits.hold_permits(access.sid) != access.accounts)
                                or (access.permits and not _same_permits(access))):
        frappe.db.rollback()
        raise AccessEnded(401, "SessionExpired", _("Your session has ended. Sign in again."))
    if access.key and not _key_holds(access.key):
        frappe.db.rollback()
        raise AccessEnded(401, "AuthenticationError", _("This API key was taken back. Nothing was saved."))
    if access.roles and not access.roles <= _roles(access.user, "lock in share mode"):
        frappe.db.rollback()
        raise AccessEnded(403, "PermissionError", _("Your permissions changed while this was being saved. Nothing was saved. Open the page again."))


def _queued():
    """When this job was queued, and the person behind it."""
    job = get_current_job()
    return (job.created_at.replace(tzinfo=job.created_at.tzinfo or timezone.utc).timestamp(), job.meta.get(ORIGIN)) if job else (None, None)


def _same_permits(access):
    for user, permit in access.permits.items():
        current = permits.account_permit(user, "lock in share mode")
        if not current or not current.account or current.id != permit:
            return False
    return True


def _stamp_origin():
    """Frappe notes on a job only the user of that moment. Code that switched to Administrator would hide the person who asked,
    so the person of the request or job that queued it is noted too, and passes on to the jobs that this job queues."""
    store = Queue.enqueue_call
    if getattr(store, "egid", False):
        return

    def enqueue_call(self, *args, meta=None, **kwargs):
        access = getattr(frappe.local, "egid_access", None)
        if access:
            meta = {**(meta or {}), ORIGIN: access.user, **owner_identity.job_note(access.user)}
        return store(self, *args, meta=meta, **kwargs)

    enqueue_call.egid = True
    Queue.enqueue_call = enqueue_call


_stamp_origin()
owner_identity.install()  # this module is loaded before every request and every job
conflicts.install()
export_rights.install()
role_grants.install()


def _stopped_since(user, queued):
    permit = permits.account_permit(user)
    return not _enabled(user) or bool(permit and (not permit.account or (queued and permit.since > queued)))


def guard_job(method=None, kwargs=None, transaction_type=None):
    """before_job: work belongs to the account that queued it, as that account was then. A stop ends it, also when the account
    is opened again before the job starts. What is running is not stored."""
    user = frappe.local.job.user
    if user == "Administrator" and (kwargs or {}).get("scheduled_job_type"):
        _pause_repeated_work()
    queued, origin = _queued()
    people = sorted({user, origin} - {None, "", "Guest", "Administrator"})
    if not people:
        return  # the scheduler's own work, or a visitor's: no account to stop
    if any(_stopped_since(person, queued) for person in people):
        frappe.local.job.lang_resolved = True  # Frappe looks for the language of an account that may be deleted, and would never stop looking
        frappe.log_error(title="A queued job of a stopped account was refused", message=method)
        frappe.db.commit()
        raise frappe.PermissionError(_("The account behind this job was stopped."))
    held = {person: permits.renew_account_permit(person).id for person in people}
    frappe.db.commit()
    _watch_writes(origin or user, set(people))
    frappe.local.egid_access.update(roles=None, permits=held)


def _pause_repeated_work():
    """The scheduler runs as Administrator, also for work that a person set up. When that person's account is stopped, the work pauses
    until somebody turns it on again."""
    for doctype, person, field, on, off in (("Auto Repeat", "owner", "disabled", 0, 1), ("Auto Email Report", "user", "enabled", 1, 0)):
        for name in frappe.db.sql_list(f"""select r.name from `tab{doctype}` r join `tabUser` u on u.name = r.`{person}`
                where r.`{field}` = %s and u.enabled = 0 and u.name != 'Administrator'""", on):
            frappe.db.set_value(doctype, name, {field: off, **({"status": "Disabled"} if doctype == "Auto Repeat" else {})})
            frappe.log_error(title="Repeated work of a stopped account was paused", message=f"{doctype} {name}")
    frappe.db.commit()


def after_job(method=None, kwargs=None, result=None, transaction_type=None):
    frappe.local.egid_access = None


def after_request(response=None, request=None):
    """The answer is ready and its work is stored. What Frappe notes after it (last seen) is not a step of the person."""
    frappe.local.egid_access = None
