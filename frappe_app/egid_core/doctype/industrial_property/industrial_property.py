import frappe
from frappe import _
from frappe.model.document import Document


class IndustrialProperty(Document):
    def validate(self):
        if self.area_sqm is not None and self.area_sqm <= 0:
            frappe.throw(_("Area must be greater than zero."))

        if self.publication_status == "Published" and not self.verified_by:
            frappe.throw(_("A property must be verified by EGID before publication."))

        if self.publication_status == "Published" and not self.verified_on:
            frappe.throw(_("Verification date is required before publication."))

        if self.publication_status == "Published":
            allowed = {"System Manager", "EGID Property Reviewer"}
            if not (allowed & set(frappe.get_roles())):
                frappe.throw(_("Only an EGID Property Reviewer may publish a property."))
