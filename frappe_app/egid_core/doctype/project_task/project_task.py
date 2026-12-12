import frappe
from frappe import _
from frappe.model.document import Document


class ProjectTask(Document):
    def validate(self):
        if self.status == "Completed" and not self.completion_note:
            frappe.throw(_("A completion note is required to complete a task."))
        if self.due_date and self.start_date and self.due_date < self.start_date:
            frappe.throw(_("Task due date cannot precede its start date."))
