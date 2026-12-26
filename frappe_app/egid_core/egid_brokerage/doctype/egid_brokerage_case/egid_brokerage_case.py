import frappe
from frappe import _
from frappe.model.document import Document


class EGIDBrokerageCase(Document):
    def validate(self):
        from egid_core.security import require_brokerage_operator
        require_brokerage_operator("brokerage_case_document_workflow")
        if self.is_new():
            if self.status != "New" or self.assigned_broker:
                frappe.throw(_("New brokerage cases must start unassigned in New status."))
            self.opened_by = frappe.session.user
        else:
            previous = self.get_doc_before_save()
            if previous and any(previous.get(field) != self.get(field) for field in ("status", "assigned_broker")) and not getattr(frappe.flags, "egid_brokerage_workflow_action", False):
                frappe.throw(_("Case assignment and status changes must use the EGID brokerage workflow."))

        inquiry = frappe.get_doc("EGID Asset Inquiry", self.source_inquiry)
        if inquiry.asset != self.industrial_asset:
            frappe.throw(_("Brokerage case asset must match its source inquiry."))
        if inquiry.requested_by and inquiry.requested_by != self.client:
            frappe.throw(_("Brokerage case client must match the source inquiry owner."))
        asset = frappe.get_doc("EGID Industrial Asset", self.industrial_asset)
        if asset.verification_status != "Verified" or asset.publication_status != "Published":
            frappe.throw(_("Brokerage cases require a verified and published industrial asset."))

    def on_trash(self):
        frappe.throw(_("Brokerage case records are retained for audit and cannot be deleted."), frappe.PermissionError)
