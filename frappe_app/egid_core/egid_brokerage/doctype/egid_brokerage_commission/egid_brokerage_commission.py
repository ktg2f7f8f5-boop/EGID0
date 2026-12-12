import frappe
from frappe.model.document import Document


class EGIDBrokerageCommission(Document):
    def validate(self):
        if self.is_new() and (self.status != "Pending" or self.paid_on):
            frappe.throw("New commissions must start as Pending and cannot be pre-paid.")
        deal = frappe.get_doc("EGID Brokerage Deal", self.deal)
        if deal.status != "Completed":
            frappe.throw("Commission can only be issued for a completed deal.")
        if self.commission_amount is None or self.commission_amount <= 0:
            frappe.throw("Commission amount must be greater than zero.")

        previous = self.get_doc_before_save() if not self.is_new() else None
        if previous and previous.status != self.status:
            payment_settlement = getattr(frappe.flags, "egid_brokerage_payment_settlement", False)
            invoice_transition = (
                previous.status == "Pending"
                and self.status == "Invoiced"
                and (frappe.has_role("EGID Finance Officer") or frappe.has_role("System Manager"))
            )
            if not payment_settlement and not invoice_transition:
                frappe.throw("Commission status changes must use the finance workflow.")

        receipts = frappe.get_all(
            "EGID Brokerage Payment Receipt",
            filters={"commission": self.name},
            fields=["amount", "currency"],
        )
        total = sum((row.amount or 0) for row in receipts)
        if any(row.currency != self.currency for row in receipts):
            frappe.throw("Receipt currency must match the commission currency.")
        if self.status == "Paid" and total != self.commission_amount:
            frappe.throw("Commission can only be marked paid when recorded receipts exactly settle it.")
        if total > self.commission_amount:
            frappe.throw("Recorded receipts cannot exceed the commission amount.")
        if self.status == "Partially Paid" and not (0 < total < self.commission_amount):
            frappe.throw("Partially Paid requires receipts below the full commission amount.")
