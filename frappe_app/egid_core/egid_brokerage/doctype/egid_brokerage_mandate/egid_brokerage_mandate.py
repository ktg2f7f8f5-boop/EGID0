import frappe
from frappe.model.document import Document


class EgidBrokerageMandate(Document):
    def validate(self):
        if self.commission_value is None or self.commission_value <= 0:
            frappe.throw("Commission value must be greater than zero.")
        if self.start_date and self.end_date and self.end_date < self.start_date:
            frappe.throw("Mandate end date cannot precede its start date.")
        if self.status == "Active" and not self.approved_by:
            frappe.throw("An approved mandate must identify its approver.")
