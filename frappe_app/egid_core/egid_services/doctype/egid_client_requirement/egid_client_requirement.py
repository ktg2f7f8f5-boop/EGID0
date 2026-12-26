import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.classification import find, validate_activity


class EGIDClientRequirement(Document):
    """What one client is looking for. Only the client writes it; staff read it."""

    def validate(self):
        from egid_core.security import require_egid_client

        if require_egid_client("client_requirement_write") != self.client_user:
            frappe.throw(_("Only the client can change this requirement."), frappe.PermissionError)
        validate_activity(self)
        for field in ("first_city", "second_city"):
            city = find("Industrial City", self.get(field))
            if city:
                self.set(field, city.title_ar)
        if self.second_city and self.second_city == self.first_city:
            frappe.throw(_("Choose an alternative city different from the preferred one."))
        if (self.minimum_area_sqm or 0) < 0 or (self.maximum_budget or 0) < 0:
            frappe.throw(_("Area and budget cannot be negative."))
