import frappe
from frappe import _
from frappe.model.document import Document


class InvestorProfile(Document):
    def validate(self):
        if self.investment_capacity_min and self.investment_capacity_max:
            if self.investment_capacity_min > self.investment_capacity_max:
                frappe.throw(_("Minimum investment capacity cannot exceed maximum capacity."))
