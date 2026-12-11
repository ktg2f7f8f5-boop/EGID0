import frappe
from frappe.model.document import Document


class EGIDAssetInquiry(Document):
    def validate(self):
        if not self.asset:
            frappe.throw("An industrial asset is required.")
        asset = frappe.get_doc("EGID Industrial Asset", self.asset)
        if asset.publication_status != "Published" or asset.verification_status != "Verified":
            frappe.throw("Inquiries can only be linked to verified, published assets.")
