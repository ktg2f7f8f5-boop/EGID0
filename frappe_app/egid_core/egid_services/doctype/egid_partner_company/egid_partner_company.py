import frappe
from frappe import _

from egid_core.egid_projects.controlled_record import ControlledRecord


class EGIDPartnerCompany(ControlledRecord):
    """A company that answers assigned requests. Its account opens only after an independent review."""

    WORKFLOW_FIELDS = ("status", "account_user", "submitted_by", "decided_by", "decided_on", "decision_note")
    EDITABLE = ("Draft", "Rejected", "Suspended")

    def check(self):
        self.representative_email = (self.representative_email or "").strip().lower()
        if frappe.db.exists("EGID Partner Company", {"representative_email": self.representative_email, "name": ["!=", self.name]}):
            frappe.throw(_("This email already belongs to another company."))
