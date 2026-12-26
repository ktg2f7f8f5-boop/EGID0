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
    context.arabic_values = _arabic_values()
    context.show_sidebar = False


def _arabic_values():
    """Arabic names of the stored status and stage values the customer can see."""
    values = {}
    for doctype in ("EGID Project", "EGID Project Milestone", "EGID Service Request"):
        for field in frappe.get_meta(doctype).get("fields", {"fieldtype": "Select"}):
            for option in filter(None, (field.options or "").split("\n")):
                values[option] = _(option, "ar")
    return values
