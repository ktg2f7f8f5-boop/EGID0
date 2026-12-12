import frappe
from frappe.model.document import Document


class EGIDBrokerageDeal(Document):
    def validate(self):
        if self.is_new() and (self.status != "Pending" or self.closed_on):
            frappe.throw("New deals must start as Pending and cannot be pre-completed.")
        previous = self.get_doc_before_save() if not self.is_new() else None
        if previous and any(previous.get(field) != self.get(field) for field in ("status", "closed_on")) and not getattr(frappe.flags, "egid_brokerage_workflow_action", False):
            frappe.throw("Deal completion and status changes must use the EGID brokerage workflow.")
        mandate = frappe.get_doc("EGID Brokerage Mandate", self.mandate)
        if mandate.status != "Active":
            frappe.throw("A deal can only be opened under an active approved mandate.")
        offer = frappe.get_doc("EGID Brokerage Offer", self.accepted_offer)
        if offer.status != "Accepted":
            frappe.throw("A deal must reference an accepted offer.")
        if offer.mandate != self.mandate or offer.industrial_asset != self.industrial_asset:
            frappe.throw("Deal, offer and mandate must refer to the same mandate and industrial asset.")
        if self.agreed_amount is None or self.agreed_amount <= 0:
            frappe.throw("Agreed amount must be greater than zero.")
        if self.status == "Completed" and not self.closed_on:
            frappe.throw("Completed deals require a closing timestamp.")
