import frappe
from frappe import _
from frappe.model.document import Document


class EGIDGovernanceLog(Document):
    """Written once by egid_core.governance and never changed, by anyone."""

    def validate(self):
        if not self.is_new():
            self._refuse()

    def on_trash(self):
        self._refuse()

    def before_rename(self, *args, **kwargs):
        self._refuse()

    def _refuse(self):
        frappe.throw(_("Governance records cannot be changed or deleted."), frappe.PermissionError)
