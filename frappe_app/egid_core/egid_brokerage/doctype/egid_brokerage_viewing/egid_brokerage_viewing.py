import frappe
from frappe.model.document import Document


class EgidBrokerageViewing(Document):
    def validate(self):
        if self.status == "Completed" and (not self.completed_by or not self.completed_on):
            frappe.throw("Completed viewings require completion actor and timestamp.")
