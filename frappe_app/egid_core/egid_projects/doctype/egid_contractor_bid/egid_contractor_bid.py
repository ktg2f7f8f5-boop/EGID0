import frappe
from frappe import _
from frappe.utils import cint, flt

from egid_core.egid_projects.controlled_record import ControlledRecord


class EGIDContractorBid(ControlledRecord):
    """One contractor's prices. Items and quantities always come from the bill, never from the bid.
    Every step on a bid holds its bill, as the proposal and the award do. So one comes after the other, and the later one reads what the earlier one stored.
    Frappe holds a bid that is deleted before its bill. Against an award in the same moment one of the two is refused, and is asked again."""

    def check_if_latest(self):
        if self.boq:
            frappe.db.get_value("EGID BOQ", self.boq, "name", for_update=True)  # the bill first, then the bid: the order of the award
        super().check_if_latest()

    def check(self):
        boq = frappe.get_doc("EGID BOQ", self.boq, for_update=True)
        if boq.status != "Issued":
            frappe.throw(_("Bids are recorded only while the bill of quantities is issued."))
        if not frappe.get_doc("EGID Contractor", self.contractor).is_qualified:
            frappe.throw(_("This contractor is not qualified, or the qualification has ended."))
        if frappe.db.get_value("EGID Contractor Bid", {"boq": self.boq, "contractor": self.contractor, "name": ["!=", self.name or ""]}, "name", for_update=True):
            frappe.throw(_("This contractor already has a bid here. Edit it instead."))
        if boq.bids_due_on and str(self.received_on) > str(boq.bids_due_on):
            frappe.throw(_("The bid arrived after the last day for bids."))
        given = {row.item_code: flt(row.unit_price) for row in self.prices}
        if any(price < 0 for price in given.values()) or cint(self.duration_days) <= 0 or cint(self.warranty_months) < 0:
            frappe.throw(_("Prices, duration and warranty cannot be negative, and the duration cannot be zero."))
        if not 0 <= cint(self.technical_score) <= 100 or (cint(self.technical_score) and not (self.technical_note or "").strip()):
            frappe.throw(_("Give a technical score from 0 to 100 and write its reason."))
        self.set("prices", [{
            "item_code": row.item_code, "description": row.description, "unit": row.unit, "quantity": row.quantity,
            "unit_price": given.get(row.item_code, 0), "amount": flt(flt(row.quantity) * given.get(row.item_code, 0), 2)} for row in boq.items])
        self.total = flt(sum(row.amount for row in self.prices), 2)
        self.unpriced_items = sum(1 for row in self.prices if not flt(row.unit_price))

    def on_trash(self):
        super().on_trash()
        if frappe.db.get_value("EGID BOQ", self.boq, "status", for_update=True) != "Issued":
            frappe.throw(_("Bids are recorded only while the bill of quantities is issued."))
