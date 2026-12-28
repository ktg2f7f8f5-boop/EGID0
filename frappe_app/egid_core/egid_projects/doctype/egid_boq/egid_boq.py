import frappe
from frappe import _
from frappe.utils import cint, flt

from egid_core.egid_projects.controlled_record import ControlledRecord

WEIGHTS = ("price_weight", "technical_weight", "duration_weight", "warranty_weight")


class EGIDBOQ(ControlledRecord):
    """Quantities that every contractor prices alike. Frozen once issued, so all bids answer the same list."""

    WORKFLOW_FIELDS = ("status", "proposed_bid", "proposed_total", "award_reason", "proposed_by", "decided_by", "decided_on", "decision_note")

    def check(self):
        codes = [(row.item_code or "").strip() for row in self.items]
        if len(set(codes)) != len(codes):
            frappe.throw(_("Each item needs its own code."))
        if any(flt(row.quantity) <= 0 for row in self.items):
            frappe.throw(_("Every quantity must be more than zero."))
        if any(cint(self.get(field)) < 0 for field in WEIGHTS) or sum(cint(self.get(field)) for field in WEIGHTS) != 100:
            frappe.throw(_("The comparison weights must add up to 100."))
