import frappe
from frappe.model.document import Document


class EGIDConsultationPaymentReceipt(Document):
    def validate(self):
        if self.amount is None or self.amount <= 0:
            frappe.throw("Settlement amount must be greater than zero.")
        if self.confirmation_type not in ("Settlement Document", "Settlement Statement", "Manual Confirmation"):
            frappe.throw("Choose a supported settlement confirmation type.")
        if self.confirmation_type in ("Settlement Document", "Settlement Statement") and not self.evidence_file:
            frappe.throw("A private settlement document or statement is required.")
        if self.confirmation_type == "Manual Confirmation" and not (self.confirmation_note or "").strip():
            frappe.throw("A reasoned finance confirmation note is required.")
        if self.evidence_file:
            is_private = frappe.db.get_value(
                "File", {"file_url": self.evidence_file}, "is_private"
            )
            if not is_private:
                frappe.throw("Settlement evidence must be stored as a private file.")
        if self.is_new():
            if not ({"EGID Finance Officer", "System Manager"} & set(frappe.get_roles())):
                frappe.throw("Only the owner or authorized EGID Finance can record settlements.", frappe.PermissionError)
            self.recorded_by = frappe.session.user
            self.recorded_on = self.recorded_on or frappe.utils.now_datetime()
            self.paid_on = self.paid_on or frappe.utils.now_datetime()
            self.receipt_reference = self.receipt_reference or self.name
        else:
            frappe.throw("Consultation settlement records are append-only and cannot be edited.")

    def on_trash(self):
        frappe.throw("Consultation settlement records are append-only and cannot be deleted.")
