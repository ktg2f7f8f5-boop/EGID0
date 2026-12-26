import frappe
from frappe import _
from frappe.model.document import Document

VERIFIABLE_CLAIMS = {
    "stock_status": "stock_status_verified",
    "lead_time_days": "lead_time_verified",
    "warranty_months": "warranty_verified",
    "certifications": "certifications_verified",
}
REVIEW_FIELDS = (
    "supplier_identity_verified", *VERIFIABLE_CLAIMS.values(),
    "last_verified_on", "reviewed_by", "reviewed_on", "published_by", "published_on",
)
WORKFLOW_FIELDS = ("publication_status", "review_notes", *REVIEW_FIELDS)


class EGIDStoreProduct(Document):
    def validate(self):
        if getattr(frappe.flags, "egid_store_product_workflow_action", False):
            self._validate_workflow_state()
            return

        from egid_core.security import require_project_manager
        require_project_manager("store_product_document_write")
        if self.is_new():
            self.publication_status = "Draft"
            self.review_notes = None
            for field in REVIEW_FIELDS:
                self.set(field, None)
        else:
            previous = self.get_doc_before_save()
            if previous.publication_status != "Draft":
                frappe.throw(_("Withdraw this product to draft before editing it."))
            if any(self.get(field) != previous.get(field) for field in WORKFLOW_FIELDS):
                frappe.throw(_("Review and publication fields can only change through EGID store actions."),
                             frappe.PermissionError)
        if self.image and not self.image.startswith("/files/"):
            frappe.throw(_("The product image must be a public file uploaded to EGID."))

    def _validate_workflow_state(self):
        if self.publication_status in ("Approved", "Published") and not (
            self.supplier_identity_verified and self.reviewed_by and self.last_verified_on
        ):
            frappe.throw(_("A product cannot be approved before the supplier and product are verified."))
        if self.publication_status == "Published" and not (self.published_by and self.published_on):
            frappe.throw(_("Published products require a publication record."))

    def on_trash(self):
        frappe.throw(_("Store product records are retained for audit and cannot be deleted."), frappe.PermissionError)
