import frappe
from frappe import _
from frappe.model.document import Document

from egid_core.security import record_refusal


class EGIDMoneySeat(Document):
    """The owner knows that this account is in the hands of its own person. Written by egid_core.money_seats only."""

    def validate(self):
        if not getattr(frappe.flags, "egid_contracting_action", False):
            self._refuse()

    def on_trash(self):
        self._refuse()

    def before_rename(self, old, new, merge=False):
        self._refuse()

    def _refuse(self):
        record_refusal("money_seat", "changed outside its own steps", self)
        frappe.throw(_("This record can only change through its approval actions."), frappe.PermissionError)
