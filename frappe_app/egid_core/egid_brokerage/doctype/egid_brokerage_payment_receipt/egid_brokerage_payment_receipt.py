import frappe
from frappe.model.document import Document


class EGIDBrokeragePaymentReceipt(Document):
    def validate(self):
        if not self.receipt_reference:
            self.receipt_reference = self.name
        if self.amount is None or self.amount <= 0:
            frappe.throw("Receipt amount must be greater than zero.")
        if self.confirmation_type and self.confirmation_type not in ("Settlement Document", "Settlement Statement", "Manual Confirmation"):
            frappe.throw("Choose a supported settlement confirmation type.")
        if self.is_new() and not self.confirmation_type:
            frappe.throw("A settlement confirmation type is required.")
        if self.confirmation_type in ("Settlement Document", "Settlement Statement") and not self.evidence_file:
            frappe.throw("A private settlement document or statement is required.")
        if self.confirmation_type == "Manual Confirmation" and not (self.confirmation_note or "").strip():
            frappe.throw("A reasoned finance confirmation note is required.")
        if self.evidence_file:
            is_private = frappe.db.get_value("File", {"file_url": self.evidence_file}, "is_private")
            if not is_private:
                frappe.throw("Commission receipt evidence must be stored as a private file.")
        if self.is_new():
            if not ({"EGID Finance Officer", "System Manager"} & set(frappe.get_roles())):
                frappe.throw("Only EGID Finance can record commission receipts.", frappe.PermissionError)
            self.recorded_by = frappe.session.user
            self.reconciliation_status = "Pending Reconciliation"
        else:
            if not getattr(frappe.flags, "egid_brokerage_receipt_reconciliation", False):
                frappe.throw("Payment receipts are append-only; only the reconciliation workflow may update their status.")
            previous = self.get_doc_before_save()
            allowed = {"reconciliation_status", "reconciled_by", "reconciled_on", "payment_entry", "allocation_reference", "confirmation_note"}
            for field in self.meta.fields:
                fieldname = field.fieldname
                if fieldname and fieldname not in allowed and getattr(previous, fieldname, None) != getattr(self, fieldname, None):
                    frappe.throw("Settlement receipt details are immutable after recording.")
        frappe.db.sql("SELECT name FROM `tabEGID Brokerage Commission` WHERE name = %s FOR UPDATE", self.commission)
        commission = frappe.get_doc("EGID Brokerage Commission", self.commission)
        if commission.status not in ("Pending", "Invoiced", "Partially Paid"):
            frappe.throw("Receipts can only be recorded against an open commission.")
        if self.currency != commission.currency:
            frappe.throw("Receipt currency must match the commission currency.")
        if self.payment_reference and frappe.get_all(
            "EGID Brokerage Payment Receipt",
            filters={"commission": self.commission, "payment_reference": self.payment_reference, "name": ["!=", self.name]},
            pluck="name",
            limit=1,
        ):
            frappe.throw("This commission settlement reference has already been recorded.")
        existing = frappe.get_all("EGID Brokerage Payment Receipt", filters={"commission": self.commission, "name": ["!=", self.name], "reconciliation_status": ["in", ["Pending Reconciliation", "Reconciled"]]}, fields=["amount"])
        total = sum((row.amount or 0) for row in existing)
        if total + self.amount > commission.commission_amount:
            frappe.throw("Receipt evidence would exceed the commission amount.")

    def on_trash(self):
        frappe.throw("Payment receipts are append-only and cannot be deleted.")
