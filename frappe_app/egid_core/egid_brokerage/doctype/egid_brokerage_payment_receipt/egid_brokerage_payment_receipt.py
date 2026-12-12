import frappe
from frappe.model.document import Document


class EgidBrokeragePaymentReceipt(Document):
    def validate(self):
        if self.amount is None or self.amount <= 0:
            frappe.throw("Receipt amount must be greater than zero.")
        if not (self.evidence_url or "").startswith("https://"):
            frappe.throw("Receipt evidence must use an HTTPS URL.")
        if self.is_new():
            self.recorded_by = frappe.session.user
        if self.commission:
            commission = frappe.get_doc("EGID Brokerage Commission", self.commission)
            if self.currency != commission.currency:
                frappe.throw("Receipt currency must match the commission currency.")
            existing = frappe.get_all("EGID Brokerage Payment Receipt", filters={"commission": self.commission}, fields=["amount"])
            total = sum((row.amount or 0) for row in existing)
            if total + self.amount > commission.commission_amount:
                frappe.throw("Receipt would overpay the commission.")
