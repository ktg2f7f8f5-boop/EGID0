import frappe
from frappe.model.document import Document


class EGIDBrokerageOffer(Document):
    def validate(self):
        if self.amount is None or self.amount <= 0:
            frappe.throw("Offer amount must be greater than zero.")
        if self.parent_offer == self.name:
            frappe.throw("An offer cannot be its own counter-offer parent.")
        if self.status == "Accepted" and not self.accepted_on:
            frappe.throw("Accepted offers require an acceptance timestamp.")
