import frappe
from frappe import _
from frappe.model.document import Document


class EGIDBrokerageCase(Document):
    def validate(self):
        from egid_core.deal_check import is_result_of_check
        from egid_core.security import require_brokerage_operator
        if not (self.status == "Won" and is_result_of_check("brokerage_case", self.name)):
            require_brokerage_operator("brokerage_case_document_workflow")
        if self.is_new():
            if self.status != "New" or self.assigned_broker:
                frappe.throw(_("New brokerage cases must start unassigned in New status."))
            self.opened_by = frappe.session.user
        else:
            previous = self.get_doc_before_save()
            if previous and any(map(self.has_value_changed, ("status", "assigned_broker", "opened_by"))) and not getattr(frappe.flags, "egid_brokerage_workflow_action", False):
                frappe.throw(_("Case assignment and status changes must use the EGID brokerage workflow."))

            if previous and previous.status in ("Won", "Lost") and any(self.has_value_changed(field.fieldname) for field in self.meta.fields):
                frappe.throw(_("A closed case cannot change."))
            if self.status == "Won" and previous and previous.status != "Won" and not frappe.db.exists("EGID Brokerage Deal", {"brokerage_case": self.name, "status": "Completed"}):
                frappe.throw(_("A case is won only by its completed deal."))

        inquiry = frappe.get_doc("EGID Asset Inquiry", self.source_inquiry)
        if inquiry.asset != self.industrial_asset:
            frappe.throw(_("Brokerage case asset must match its source inquiry."))
        if inquiry.requested_by and inquiry.requested_by != self.client:
            frappe.throw(_("Brokerage case client must match the source inquiry owner."))
        asset = frappe.get_doc("EGID Industrial Asset", self.industrial_asset)
        # The asset may be paused by then, for example because somebody else bought it. The case still has to be closed.
        if self.status not in ("Lost", "On Hold") and (asset.verification_status != "Verified" or asset.publication_status != "Published"):
            frappe.throw(_("Brokerage cases require a verified and published industrial asset."))

    def on_trash(self):
        frappe.throw(_("Brokerage case records are retained for audit and cannot be deleted."), frappe.PermissionError)
