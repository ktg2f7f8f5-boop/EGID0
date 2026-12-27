"""Project execution records that managers prepare and someone else decides on."""
import frappe
from frappe import _
from frappe.model.document import Document


class ControlledRecord(Document):
    WORKFLOW_FIELDS = ()
    EDITABLE = ("Draft",)

    def check(self):
        """Rules of one record type, on every direct save."""

    def validate(self):
        if getattr(frappe.flags, "egid_contracting_action", False):
            return
        from egid_core.security import require_project_manager

        require_project_manager("contracting_record_write")
        previous = self.get_doc_before_save()
        if previous is None:
            if self.WORKFLOW_FIELDS:
                self.status = "Draft"
            for field in self.WORKFLOW_FIELDS[1:]:
                self.set(field, None)
        elif self.WORKFLOW_FIELDS and (previous.status not in self.EDITABLE or any(
                self.has_value_changed(field) and (self.get(field) or None) != (previous.get(field) or None) for field in self.WORKFLOW_FIELDS)):
            frappe.throw(_("This record can only change through its approval actions."), frappe.PermissionError)
        self.check()

    def on_trash(self):
        from egid_core.security import require_project_manager

        require_project_manager("contracting_record_delete")
        if self.WORKFLOW_FIELDS and self.status != "Draft":
            frappe.throw(_("Only a draft can be deleted."))
