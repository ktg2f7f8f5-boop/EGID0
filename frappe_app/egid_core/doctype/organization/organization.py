import frappe
from frappe import _
from frappe.model.document import Document


class Organization(Document):
    def validate(self):
        if self.organization_type == "Company" and not self.legal_name:
            frappe.throw(_("Legal name is required for a company."))
        if self.email and "@" not in self.email:
            frappe.throw(_("Enter a valid organization email address."))
