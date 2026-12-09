import frappe
from frappe import _


def validate(doc, method=None):
    if not doc.user or not doc.organization:
        frappe.throw(_("A user and organization are required."))
    duplicate = frappe.db.exists(
        "Organization Member",
        {
            "user": doc.user,
            "organization": doc.organization,
            "name": ["!=", doc.name],
        },
    )
    if duplicate:
        frappe.throw(_("This user already has a membership for the selected organization."))
