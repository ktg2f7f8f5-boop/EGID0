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
            if self.is_demo != previous.is_demo:
                frappe.throw(_("A demo product cannot be turned into a real product. Create a new product."))
            if previous.publication_status != "Draft" and not self.is_demo:
                frappe.throw(_("Withdraw this product to draft before editing it."))
            if any(self._changed(field, previous) for field in WORKFLOW_FIELDS):
                frappe.throw(_("Review and publication fields can only change through EGID store actions."),
                             frappe.PermissionError)
        if not self.is_demo and not (self.item and self.supplier):
            frappe.throw(_("Link the ERPNext item and supplier, or mark this as a demo product."))
        if self.image and not self.image.startswith("/files/"):
            frappe.throw(_("The product image must be a public file uploaded to EGID."))

    def _changed(self, field, previous):
        """Desk sends dates as text and empty fields as blanks, so compare them by meaning."""
        return bool(self.get(field) or previous.get(field)) and self.has_value_changed(field)

    def _validate_workflow_state(self):
        if self.is_demo:
            return
        if self.publication_status in ("Approved", "Published") and not (
            self.supplier_identity_verified and self.reviewed_by and self.last_verified_on
        ):
            frappe.throw(_("A product cannot be approved before the supplier and product are verified."))
        if self.publication_status == "Published" and not (self.published_by and self.published_on):
            frappe.throw(_("Published products require a publication record."))

    def on_trash(self):
        """Frappe blocks deletion while a customer request links here, and keeps a copy of deleted records."""
        from egid_core.security import require_project_manager
        require_project_manager("store_product_delete")
        if not self.is_demo and self.publication_status != "Draft":
            frappe.throw(_("Withdraw this product to draft before deleting it."))
