import frappe
from frappe import _
from frappe.model.document import Document


class EGIDCompanyMessage(Document):
    """One line between a company and EGID. It reaches the client only when a member of staff passes it on."""

    def validate(self):
        if not getattr(frappe.flags, "egid_company_message_action", False):
            frappe.throw(_("Messages change only through the conversation actions."), frappe.PermissionError)

    def on_trash(self):
        frappe.throw(_("A message is part of the record and cannot be deleted."), frappe.PermissionError)
