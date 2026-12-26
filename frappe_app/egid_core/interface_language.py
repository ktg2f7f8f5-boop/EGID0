"""The language the visitor chose for the public pages; Arabic unless they chose English."""

import frappe


def get_interface_language():
    chosen = frappe.form_dict.get("_lang")
    if not chosen and getattr(frappe.local, "request", None):
        chosen = frappe.request.cookies.get("preferred_language")
    return "en" if chosen == "en" else "ar"
