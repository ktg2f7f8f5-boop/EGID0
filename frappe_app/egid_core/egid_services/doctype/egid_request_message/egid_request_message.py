import frappe
from frappe import _
from frappe.model.document import Document


class EGIDRequestMessage(Document):
    """One line of the conversation about a request: a client message, or an official reply with its approvals."""

    def validate(self):
        if not getattr(frappe.flags, "egid_request_message_action", False):
            frappe.throw(_("Messages change only through the conversation actions."), frappe.PermissionError)

    def on_trash(self):
        frappe.throw(_("A message is part of the record and cannot be deleted."), frappe.PermissionError)
