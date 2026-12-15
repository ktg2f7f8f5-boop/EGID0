"""Authenticated customer portal route for EGID."""

import frappe
from frappe import _

no_cache = 1


def get_context(context):
    from egid_core.security import require_egid_client
    user = require_egid_client("customer_portal_page_access")

    context.title = _("EGID Customer Portal")
    context.customer_name = frappe.db.get_value("User", user, "full_name") or user
    context.customer_email = frappe.db.get_value("User", user, "email") or ""
    context.language = frappe.db.get_value("User", user, "language") or "ar"
    context.show_sidebar = False
