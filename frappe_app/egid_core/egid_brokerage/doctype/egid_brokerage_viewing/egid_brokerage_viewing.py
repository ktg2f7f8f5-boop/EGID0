import frappe
from frappe import _
from frappe.model.document import Document


class EGIDBrokerageViewing(Document):
    def validate(self):
        from egid_core.security import require_brokerage_operator
        if not self._client_acknowledges():
            require_brokerage_operator("brokerage_viewing_document_workflow")
        case = frappe.get_doc("EGID Brokerage Case", self.brokerage_case)
        if case.industrial_asset != self.industrial_asset or case.client != self.client:
            frappe.throw(_("Viewing asset and client must match its brokerage case."))
        if self.is_new() and (self.status != "Scheduled" or self.completed_by or self.completed_on):
            frappe.throw(_("New viewings must start as Scheduled."))
        previous = self.get_doc_before_save() if not self.is_new() else None
        if previous and any(previous.get(field) != self.get(field) for field in ("status", "completed_by", "completed_on", "client_acknowledged_on")) and not getattr(frappe.flags, "egid_brokerage_workflow_action", False):
            frappe.throw(_("Viewing status changes must use the EGID brokerage workflow."))
        if self.status == "Completed" and (not self.completed_by or not self.completed_on):
            frappe.throw(_("Completed viewings require completion actor and timestamp."))
        if self.status == "Completed" and not (self.egid_representative and (self.attendees or "").strip()):
            frappe.throw(_("Record the EGID representative and who attended before completing the viewing."))
        if previous and previous.client_acknowledged_on and any(
                previous.get(field) != self.get(field) for field in ("egid_representative", "attendees", "scheduled_at")):
            frappe.throw(_("The client has acknowledged this viewing record, so it can no longer change."))

    def _client_acknowledges(self):
        """The one change a client can cause: the acknowledgement time, through its own controlled action."""
        previous = self.get_doc_before_save() if not self.is_new() else None
        return bool(
            previous and self.flags.egid_client_acknowledgement and frappe.session.user == self.client
            and self.client_acknowledged_on and not previous.client_acknowledged_on
            and all(previous.get(field.fieldname) == self.get(field.fieldname) for field in self.meta.fields
                    if field.fieldname != "client_acknowledged_on")
        )
