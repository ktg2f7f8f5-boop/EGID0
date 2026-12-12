import frappe
from frappe.model.document import Document


class EGIDBrokerageDeal(Document):
    def validate(self):
        offer = frappe.get_doc("EGID Brokerage Offer", self.accepted_offer)
        if offer.status != "Accepted":
            frappe.throw("A deal must reference an accepted offer.")
        if offer.mandate != self.mandate or offer.industrial_asset != self.industrial_asset:
            frappe.throw("Deal, offer and mandate must refer to the same mandate and industrial asset.")
        if self.agreed_amount is None or self.agreed_amount <= 0:
            frappe.throw("Agreed amount must be greater than zero.")
        if self.status == "Completed" and not self.closed_on:
            frappe.throw("Completed deals require a closing timestamp.")
