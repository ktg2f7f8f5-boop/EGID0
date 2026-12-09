import frappe
from frappe import _
from frappe.model.document import Document


class ExpertProvider(Document):
    def validate(self):
        if self.approval_status == "Approved" and not self.reviewed_by:
            frappe.throw(_("EGID reviewer is required before approving a provider."))
        if self.approval_status == "Approved" and not self.reviewed_on:
            frappe.throw(_("Review date is required before approving a provider."))
