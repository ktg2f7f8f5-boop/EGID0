import frappe
from frappe import _

from egid_core.egid_projects.controlled_record import ControlledRecord

# Whose dealing it is, by type.
CLIENT_FIELD = {"EGID Brokerage Deal": "client", "EGID Service Request": "requested_by", "EGID Project": "client_user"}


class EGIDCustomerRequest(ControlledRecord):
    """An ERPNext customer exists only for a real dealing with an accounting need, after a finance officer agrees."""

    WORKFLOW_FIELDS = ("status", "erpnext_customer", "submitted_by", "decided_by", "decided_on", "decision_note")
    EDITABLE = ("Draft", "Rejected")
    DELETABLE = ("Draft", "Rejected")

    def check(self, for_update=False):
        field = CLIENT_FIELD.get(self.source_type)
        if not field:
            frappe.throw(_("Choose the deal, request or project that this customer comes from."))
        if not self.client_user or frappe.db.get_value(self.source_type, self.source_name, field) != self.client_user:
            frappe.throw(_("This dealing does not belong to the chosen client."))
        if not frappe.db.get_value("User", self.client_user, "enabled"):
            frappe.throw(_("The client's account is not active."))
        taken = frappe.db.get_value("EGID Customer Request", {"client_user": self.client_user, "status": "Approved", "name": ["!=", self.name or ""]},
                                    for_update=for_update)
        if taken:
            frappe.throw(_("This client already has an ERPNext customer through {0}.").format(taken))
