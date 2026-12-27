import frappe
from frappe import _

from egid_core.egid_projects.controlled_record import ControlledRecord


class EGIDHandoverCertificate(ControlledRecord):
    """Preliminary handover may list open snags; final handover may not."""

    WORKFLOW_FIELDS = ("status", "submitted_by", "decided_by", "decided_on", "decision_note")
    EDITABLE = ("Draft", "Returned")

    def check(self):
        if self.signed_paper and not self.signed_paper.startswith("/private/files/"):
            frappe.throw(_("Attach the signed paper as a private file."))

    def check_ready(self):
        if not self.signed_paper:
            frappe.throw(_("Attach the signed paper certificate first."))
        if self.certificate_type != "Final":
            return
        if any(not row.resolved for row in self.snags):
            frappe.throw(_("Final handover needs every snag resolved."))
        if not frappe.db.exists("EGID Handover Certificate", {"project": self.project, "certificate_type": "Preliminary", "status": "Approved"}):
            frappe.throw(_("Final handover needs an approved preliminary handover first."))
