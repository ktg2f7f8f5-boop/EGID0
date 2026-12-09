import frappe
from frappe import _
from frappe.model.document import Document


class OrganizationMember(Document):
    def validate(self):
        if not self.user or not self.organization:
            frappe.throw(_("A user and organization are required."))
        duplicate = frappe.db.exists(
            "Organization Member",
            {
                "user": self.user,
                "organization": self.organization,
                "name": ["!=", self.name],
            },
        )
        if duplicate:
            frappe.throw(_("This user already has a membership for the selected organization."))
