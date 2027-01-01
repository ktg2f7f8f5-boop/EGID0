import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.security import record_refusal


class EGIDAvailabilityChange(Document):
    """One change of the state of a section or a service. It is written once by its step and never changed or deleted. Only the mark that the clients were told follows."""

    def _refuse(self):
        record_refusal("availability_change", "changed outside its steps", self)
        frappe.throw(_("This record can only change through its approval actions."), frappe.PermissionError)

    def validate(self):
        if self.is_new():
            allowed = getattr(frappe.flags, "egid_availability_change_action", False)
        else:
            allowed = getattr(frappe.flags, "egid_availability_told_action", False) and not any(
                self.has_value_changed(field.fieldname) for field in self.meta.fields if field.fieldname != "clients_told")
        if not allowed:
            self._refuse()

    def on_trash(self):
        self._refuse()
