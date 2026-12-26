import frappe
from frappe import _
from frappe.model.document import Document


class EGIDBrokerageViewing(Document):
    def validate(self):
        from egid_core.security import require_brokerage_operator
        require_brokerage_operator("brokerage_viewing_document_workflow")
        case = frappe.get_doc("EGID Brokerage Case", self.brokerage_case)
        if case.industrial_asset != self.industrial_asset or case.client != self.client:
            frappe.throw(_("Viewing asset and client must match its brokerage case."))
        if self.is_new() and (self.status != "Scheduled" or self.completed_by or self.completed_on):
            frappe.throw(_("New viewings must start as Scheduled."))
        previous = self.get_doc_before_save() if not self.is_new() else None
        if previous and any(previous.get(field) != self.get(field) for field in ("status", "completed_by", "completed_on")) and not getattr(frappe.flags, "egid_brokerage_workflow_action", False):
            frappe.throw(_("Viewing status changes must use the EGID brokerage workflow."))
        if self.status == "Completed" and (not self.completed_by or not self.completed_on):
            frappe.throw(_("Completed viewings require completion actor and timestamp."))
