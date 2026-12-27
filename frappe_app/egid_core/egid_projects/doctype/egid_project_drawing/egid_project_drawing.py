import frappe
from frappe import _

from egid_core.egid_projects.controlled_record import ControlledRecord


class EGIDProjectDrawing(ControlledRecord):
    """One revision of a drawing. Approving a revision retires the one before it."""

    WORKFLOW_FIELDS = ("status", "submitted_by", "decided_by", "decided_on", "decision_note")
    EDITABLE = ("Draft", "Returned")

    def check(self):
        self.drawing_number, self.revision = (self.drawing_number or "").strip().upper(), (self.revision or "").strip().upper()
        if frappe.db.exists("EGID Project Drawing", {
                "project": self.project, "drawing_number": self.drawing_number, "revision": self.revision, "name": ["!=", self.name or ""]}):
            frappe.throw(_("This revision is already registered for the drawing."))
        if not (self.drawing_file or "").startswith("/private/files/"):
            frappe.throw(_("Attach the drawing as a private file."))
