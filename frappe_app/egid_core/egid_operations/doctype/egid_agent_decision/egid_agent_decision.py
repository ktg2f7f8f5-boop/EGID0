import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.security import record_refusal


class EGIDAgentDecision(Document):
    """One decision of a person on the work of an agent, as the agent service recorded it. It is written once by its step and never changed or deleted."""

    def _refuse(self):
        record_refusal("agent_decision", "changed outside its steps", self)
        frappe.throw(_("This record can only change through its approval actions."), frappe.PermissionError)

    def validate(self):
        if not self.is_new() or not getattr(frappe.flags, "egid_contracting_action", False):
            self._refuse()

    def on_trash(self):
        self._refuse()
