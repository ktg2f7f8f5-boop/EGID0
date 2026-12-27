"""Tells the live-updates server which of its open connections belong to a session that has ended."""
import hmac

import frappe
from frappe import _
from frappe.realtime import get_socketio_secret

from egid_core import session_permits as permits

PATH = "/api/method/egid_core.api.v1.live_sessions.ended"
MOST = 5000


def from_live_server():
    given = frappe.get_request_header("X-Frappe-Socket-Secret")
    return bool(given) and hmac.compare_digest(get_socketio_secret().encode(), given.encode())


@frappe.whitelist(allow_guest=True, methods=["POST"])
def ended(sessions=None, accounts=None):
    """`sessions` are stored (hashed) session ids, `accounts` those that connected with a token. Only that server may ask."""
    if not from_live_server():
        frappe.throw(_("You are not permitted to perform this operation."), frappe.PermissionError)
    sessions, accounts = (frappe.parse_json(value) or [] for value in (sessions, accounts))
    if not all(isinstance(part, list) and len(part) <= MOST and all(isinstance(value, str) for value in part) for part in (sessions, accounts)):
        frappe.throw(_("Invalid request."))
    enabled = set(frappe.get_all("User", {"name": ["in", accounts], "enabled": 1}, pluck="name")) if accounts else set()
    return {"sessions": sorted(permits.ended(sessions)), "accounts": sorted(set(accounts) - enabled - {"Administrator"})}
