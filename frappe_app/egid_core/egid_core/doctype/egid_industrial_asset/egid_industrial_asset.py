import frappe
from frappe.model.document import Document


class EGIDIndustrialAsset(Document):
    def validate(self):
        if self.area_sqm is not None and self.area_sqm <= 0:
            frappe.throw("Area must be greater than zero.")

        if self.publication_status == "Published":
            if self.verification_status != "Verified":
                frappe.throw("Only verified industrial assets can be published.")
            if not self.reviewed_by:
                frappe.throw("A reviewer is required before publication.")
