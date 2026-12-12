import frappe
from frappe import _
from frappe.model.document import Document


class ProjectPhase(Document):
    def validate(self):
        if self.progress_percent is not None and not 0 <= self.progress_percent <= 100:
            frappe.throw(_("Progress must be between 0 and 100 percent."))
        if self.end_date and self.start_date and self.end_date < self.start_date:
            frappe.throw(_("Phase end date cannot precede its start date."))
        if self.status == "Completed" and self.progress_percent != 100:
            frappe.throw(_("A completed phase must have 100 percent progress."))
