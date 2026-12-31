import frappe
from frappe import _
from frappe.model.document import Document


class EGIDReportRecipient(Document):
    """One person who may receive one scheduled report with exactly this content, for a time and with a reason. Only the steps in api/v1/report_recipients write it."""

    def validate(self):
        if not getattr(frappe.flags, "egid_report_mail_action", False):
            frappe.throw(_("This record can only change through its approval actions."), frappe.PermissionError)
        steps = {"status", "decided_by", "decided_on", "decision_note", "valid_until", "ended_by", "ended_on", "end_reason"}
        if not self.is_new() and any(self.has_value_changed(field.fieldname) for field in self.meta.fields if field.fieldname not in steps):
            frappe.throw(_("What the owner approves does not change. Ask again."), frappe.PermissionError)

    def on_trash(self):
        frappe.throw(_("Decisions of the owner are kept and cannot be deleted."), frappe.PermissionError)
