import frappe
from frappe import _
from frappe.model.document import Document


class ServiceRequest(Document):
    def validate(self):
        if self.status == "Closed" and not self.closure_summary:
            frappe.throw(_("A closure summary is required to close a request."))
