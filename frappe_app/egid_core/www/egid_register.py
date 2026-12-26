"""Public EGID client onboarding application page."""

import frappe
from frappe import _


no_cache = 1


def get_context(context):
    from egid_core.interface_language import get_interface_language

    # A signed-in visitor's account language would otherwise override the choice made on the main page.
    context.interface_language = frappe.local.lang = get_interface_language()
    context.title = _("طلب تسجيل عميل EGID")
    context.show_sidebar = False
    context.no_breadcrumbs = True
    return context
