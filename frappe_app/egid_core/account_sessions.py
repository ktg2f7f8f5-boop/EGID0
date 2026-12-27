"""Ends the open sessions of an account that is stopped, and refuses every request that still uses one.

Frappe checks that an account is enabled only at sign-in, so an open session outlives the account.
Two layers close that:
  1. Disabling, enabling again or deleting an account ends all its sessions, and closes its live-updates connections
     (realtime/handlers.js beside this package).
  2. Every request is checked on the server against the stored session and the account, not against the cache.
     A request that was running when the sessions ended may put its session back in the cache, never in the table.
"""
import json
from contextlib import suppress

import frappe
import redis
from frappe import _
from frappe.sessions import delete_session
from frappe.utils import cint

# A page may still open as a visitor. These answer with data, so an ended session gets a refusal.
DATA_PATHS = ("/api", "/private", "/backups")


def _impersonator(sessiondata):
    try:
        return (json.loads(sessiondata or "{}") or {}).get("impersonated_by")
    except (TypeError, ValueError):
        return None


def end_sessions(user):
    """End every session of the account, and those it opened as another user. Frappe's delete commits, so call it between transactions."""
    table = frappe.qb.DocType("Sessions")
    rows = (
        frappe.qb.from_(table).select(table.sid, table.user, table.sessiondata)
        .where((table.user == user) | table.sessiondata.like("%impersonated_by%"))
    ).run(as_dict=True)
    ended = 0
    for row in rows:
        if row.user == user or _impersonator(row.sessiondata) == user:
            delete_session(sid_hash=row.sid, user=row.user, reason="Account access ended")
            ended += 1
    _close_live_connections(user)
    return ended


def _close_live_connections(user):
    from frappe.utils.background_jobs import get_redis_connection_without_auth

    # Without Redis there are no live updates either. Each connection also checks its account again by itself.
    with suppress(redis.exceptions.ConnectionError):
        get_redis_connection_without_auth().publish("egid_sessions_ended", json.dumps({"namespace": frappe.local.site, "user": user}))


def end_sessions_after_commit(user):
    """The decision is stored first, as one step. A step that fails and rolls back ends nothing."""
    frappe.db.after_commit.add(lambda: end_sessions(user))


def before_account_enabled(doc, method=None):
    """User validate: a session that is somehow left from before must not work once the account is enabled again."""
    previous = doc.get_doc_before_save()
    if previous and cint(doc.enabled) and not cint(previous.enabled):
        end_sessions(doc.name)


def after_account_change(doc, method=None):
    """User on_update: a disabled account keeps no session."""
    previous = doc.get_doc_before_save()
    if previous and cint(previous.enabled) and not cint(doc.enabled):
        end_sessions_after_commit(doc.name)


def after_account_delete(doc, method=None):
    end_sessions_after_commit(doc.name)


def _enabled(user):
    return user == "Administrator" or bool(cint(frappe.db.get_value("User", user, "enabled")))


def guard_session():
    """Before every request: the session must still be stored, and its account must be enabled."""
    session = getattr(frappe.local, "session", None)
    current = getattr(frappe.local, "session_obj", None)
    if not getattr(frappe.local, "request", None) or not session or not current or session.user in (None, "", "Guest"):
        return
    table = frappe.qb.DocType("Sessions")
    row = frappe.qb.from_(table).select(table.user, table.sessiondata).where(table.sid == current.sid_hash).run(as_dict=True)
    if row and row[0].user == session.user and _enabled(session.user):
        opened_by = _impersonator(row[0].sessiondata)
        if not opened_by or _enabled(opened_by):
            return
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
    if user in ("", "Guest") or _enabled(user):
        return
    frappe.set_user("Guest")
    raise frappe.AuthenticationError(_("Your session has ended. Sign in again."))
