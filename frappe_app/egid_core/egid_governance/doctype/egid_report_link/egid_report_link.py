import frappe
from frappe import _
from frappe.model.document import Document


class EGIDReportLink(Document):
    """A link that went out by e-mail. The key itself is only in the letter; here is what it can be recognised by."""

    def validate(self):
        if not getattr(frappe.flags, "egid_report_mail_action", False):
            frappe.throw(_("This record can only change through its approval actions."), frappe.PermissionError)

    def on_trash(self):
        frappe.throw(_("Links that went out are kept on record and cannot be deleted. Cancel the link."), frappe.PermissionError)
