"""Two gaps in Frappe's sign-in that EGID closes.

1. The address of a visitor. Frappe believes the first address in X-Forwarded-For, and the visitor writes that one.
   The proxy adds the address it saw at the end, so EGID counts from the end.
   Site setting (site_config.json):
     egid_proxy_hops  how many proxies of ours a request passes, 1 by default, 0 for none
2. A two-step code. Frappe accepts the same code again until its 30 seconds end. EGID lets each code sign in once.
"""
import hashlib
import ipaddress
import unicodedata

import frappe
from frappe import _
from frappe.utils import cint

CODE_SECONDS = 600  # longer than any code lives: an app code 30 seconds, one by mail or message five minutes


def _valid(address):
    try:
        return str(ipaddress.ip_address((address or "").strip()))
    except ValueError:
        return None


def visitor_address(forwarded, connection, hops):
    """The address that our outermost proxy saw. Anything before it was written by the visitor."""
    seen = [part for part in (forwarded or "").split(",") if part.strip()]
    if hops > 0 and seen:
        return _valid(seen[-min(hops, len(seen))]) or _valid(connection)
    return _valid(connection)


def set_visitor_address(login_manager=None):
    """Runs before Frappe checks a password, and before every request."""
    request = getattr(frappe.local, "request", None)
    if not request or frappe._dev_server:  # the development server already uses the connection itself
        return
    setting = frappe.conf.get("egid_proxy_hops")
    address = visitor_address(request.headers.get("X-Forwarded-For"), request.remote_addr, 1 if setting is None else cint(setting))
    if not address or address == frappe.local.request_ip:
        return
    frappe.local.request_ip = address
    user = getattr(getattr(frappe.local, "session", None), "user", None)
    if not login_manager and user not in (None, "", "Guest"):
        from frappe.auth import validate_ip_address

        # Frappe compared the allowed addresses of this account with the address that the visitor wrote.
        validate_ip_address(user)


def use_code_once(login_manager):
    """Runs after Frappe accepts the password and the code, and before it opens the session."""
    code = frappe.form_dict.get("otp") if getattr(frappe.local, "request", None) else None
    user = login_manager.user
    if not code or user in (None, "", "Guest"):
        return
    # Frappe treats other forms of the same digits as equal, so they count as the same code here too.
    code = unicodedata.normalize("NFKC", str(code)).strip()
    key = "egid:used-code:" + hashlib.sha256(f"{user}:{code}".encode()).hexdigest()
    if not frappe.cache.set(frappe.cache.make_key(key), 1, nx=True, ex=CODE_SECONDS):
        frappe.throw(_("This code was already used. Wait for the next one."), frappe.AuthenticationError)
