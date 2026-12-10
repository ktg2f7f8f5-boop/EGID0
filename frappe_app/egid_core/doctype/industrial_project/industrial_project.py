import frappe
from frappe import _
from frappe.model.document import Document


class IndustrialProject(Document):
    def validate(self):
        if self.estimated_budget is not None and self.estimated_budget < 0:
            frappe.throw(_("Estimated budget cannot be negative."))
        if self.target_date and self.start_date and self.target_date < self.start_date:
            frappe.throw(_("Target date cannot be earlier than the start date."))
        if self.lifecycle_status == "Operational" and not self.actual_start_date:
            frappe.throw(_("Actual start date is required before marking a project operational."))
