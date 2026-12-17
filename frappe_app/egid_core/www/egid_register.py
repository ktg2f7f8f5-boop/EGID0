"""Public EGID client onboarding application page."""

import frappe


no_cache = 1


def get_context(context):
    context.title = "طلب تسجيل عميل EGID"
    context.show_sidebar = False
    context.no_breadcrumbs = True
    return context
