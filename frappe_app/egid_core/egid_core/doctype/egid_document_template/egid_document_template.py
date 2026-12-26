import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.site_content import require_content_editor


class EGIDDocumentTemplate(Document):
    """The text of a contract or record. Nothing prints as ready to sign before the owner approves the reviewed text."""

    def validate(self):
        require_content_editor("document_template_write")
        previous = self.get_doc_before_save()
        if frappe.flags.egid_template_workflow_action:
            return
        if self.status != (previous.status if previous else "Draft"):
            frappe.throw(_("Use the approval button to change the template status."), frappe.PermissionError)
        if previous and previous.status != "Draft":
            frappe.throw(_("An approved text cannot change. Add a new version instead."))
        self.reviewed_by_name = self.approved_by = self.approved_on = None

    def on_trash(self):
        require_content_editor("document_template_delete")
        if self.status != "Draft":
            frappe.throw(_("Only a draft template can be deleted."), frappe.PermissionError)
