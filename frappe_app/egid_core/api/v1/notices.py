"""The signed-in person's own EGID notices."""
import frappe
from frappe import _

from egid_core.notices import LINKED


def _mine():
    if frappe.session.user == "Guest":
        frappe.throw(_("Sign in to see your notices."), frappe.PermissionError)
    return {"for_user": frappe.session.user, "document_type": ["in", LINKED]}


@frappe.whitelist(methods=["GET"])
def get_my_notices():
    rows = frappe.get_all("Notification Log", _mine(), ["title", "document_type", "read", "creation"],
                          order_by="creation desc", limit=30)
    unread = frappe.db.count("Notification Log", {**_mine(), "read": 0})
    return {"unread": unread, "items": [
        {"title": row.title, "read": bool(row.read), "sent_on": row.creation,
         "about": "project" if row.document_type == "EGID Project" else "request"} for row in rows]}


@frappe.whitelist(methods=["POST"])
def mark_all_read():
    for name in frappe.get_all("Notification Log", {**_mine(), "read": 0}, pluck="name"):
        notice = frappe.get_doc("Notification Log", name)
        notice.read = 1
        notice.save(ignore_permissions=True)
    return {"unread": 0}
