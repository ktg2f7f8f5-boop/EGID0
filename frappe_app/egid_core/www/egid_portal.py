"""Authenticated customer portal route for EGID."""

import frappe
from frappe import _

no_cache = 1


def get_context(context):
    user = frappe.session.user
    if user == "Guest":
        frappe.throw(_("Please sign in to access your EGID customer portal."), frappe.PermissionError)

    if "EGID Client" not in set(frappe.get_roles(user)):
        frappe.throw(_("This page is available to registered EGID clients only."), frappe.PermissionError)

    context.title = _("EGID Customer Portal")
    context.customer_name = frappe.db.get_value("User", user, "full_name") or user
    context.customer_email = frappe.db.get_value("User", user, "email") or ""
    context.language = frappe.db.get_value("User", user, "language") or "ar"
    context.show_sidebar = False
