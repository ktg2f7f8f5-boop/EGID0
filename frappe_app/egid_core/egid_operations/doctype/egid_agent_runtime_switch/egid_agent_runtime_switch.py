import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.security import record_refusal


class EGIDAgentRuntimeSwitch(Document):
    """The one switch of the agents. Nobody edits it as a form: the owner opens it and the AI operations staff or the owner close it, each with a reason."""

    def validate(self):
        if not getattr(frappe.flags, "egid_contracting_action", False):
            record_refusal("agent_runtime_switch", "changed outside its steps", self)
            frappe.throw(_("This record can only change through its approval actions."), frappe.PermissionError)
