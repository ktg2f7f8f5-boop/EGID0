import frappe
from frappe.model.document import Document


class EGIDBrokeragePaymentReceipt(Document):
    def validate(self):
        # The autoname is assigned before validate() during insert. Keep the
        # internal receipt identifier separate from the bank transfer reference.
        if not self.receipt_reference:
            self.receipt_reference = self.name

        if self.amount is None or self.amount <= 0:
            frappe.throw("Receipt amount must be greater than zero.")
        if not self.evidence_file:
            frappe.throw("A private receipt evidence attachment is required.")
        evidence_is_private = frappe.db.get_value(
            "File", {"file_url": self.evidence_file}, "is_private"
        )
        if not evidence_is_private:
            frappe.throw("Commission receipt evidence must be stored as a private file.")
        if self.is_new():
            if not ({"EGID Finance Officer", "System Manager"} & set(frappe.get_roles())):
                frappe.throw("Only EGID Finance can record commission receipts.", frappe.PermissionError)
            self.recorded_by = frappe.session.user
            self.reconciliation_status = "Pending Reconciliation"
        else:
            frappe.throw("Payment receipts are append-only and cannot be edited.")

        # Serialize evidence intake per commission. This prevents duplicate
        # evidence submissions from exceeding the agreed commission amount.
        frappe.db.sql(
            "SELECT name FROM `tabEGID Brokerage Commission` WHERE name = %s FOR UPDATE",
            self.commission,
        )
        commission = frappe.get_doc("EGID Brokerage Commission", self.commission)
        if commission.status not in ("Invoiced", "Partially Paid"):
            frappe.throw("Receipts can only be recorded against an invoiced commission.")
        if self.currency != commission.currency:
            frappe.throw("Receipt currency must match the commission currency.")
        existing = frappe.get_all(
            "EGID Brokerage Payment Receipt",
            filters={"commission": self.commission},
            fields=["amount"],
        )
        total = sum((row.amount or 0) for row in existing)
        if total + self.amount > commission.commission_amount:
            frappe.throw("Receipt evidence would exceed the commission amount.")

    def on_trash(self):
        frappe.throw("Payment receipts are append-only and cannot be deleted.")
