import frappe
from frappe.model.document import Document


class EGIDBrokerageOffer(Document):
    def validate(self):
        if self.is_new() and (self.status != "Submitted" or self.accepted_on):
            frappe.throw("New offers must start as Submitted and cannot be pre-accepted.")
        previous = self.get_doc_before_save() if not self.is_new() else None
        if previous and any(previous.get(field) != self.get(field) for field in ("status", "accepted_on")) and not getattr(frappe.flags, "egid_brokerage_workflow_action", False):
            frappe.throw("Offer acceptance and status changes must use the EGID brokerage workflow.")
        if self.amount is None or self.amount <= 0:
            frappe.throw("Offer amount must be greater than zero.")
        if self.parent_offer == self.name:
            frappe.throw("An offer cannot be its own counter-offer parent.")
        if self.status == "Accepted" and not self.accepted_on:
            frappe.throw("Accepted offers require an acceptance timestamp.")
