import frappe
from frappe import _
from frappe.model.document import Document


WRITER = object()  # known only to the code that writes the logs: nothing that arrives from outside can be this object


class EGIDGovernanceLog(Document):
    """Written once by egid_core.governance and never changed, by anyone. Nobody else adds a record either."""

    def validate(self):
        if not self.is_new() or self.flags.writer is not WRITER:
            self._refuse()

    def on_trash(self):
        self._refuse()

    def before_rename(self, *args, **kwargs):
        self._refuse()

    def _refuse(self):
        frappe.throw(_("Governance records cannot be changed or deleted."), frappe.PermissionError)
