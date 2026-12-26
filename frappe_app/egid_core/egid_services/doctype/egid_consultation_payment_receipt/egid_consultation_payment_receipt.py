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
        if not self.is_new():
            frappe.throw("Consultation settlement records are append-only and cannot be edited.")
        from egid_core.security import require_finance_operator
        require_finance_operator("consultation_receipt_document_create")
        frappe.db.sql(
            "SELECT name FROM `tabEGID Service Request` WHERE name = %s FOR UPDATE",
            self.service_request,
        )
        parent = frappe.get_doc("EGID Service Request", self.service_request)
        if parent.request_type != "Consultation":
            frappe.throw("Settlement receipt must reference a consultation request.")
        if not parent.consultation_fee_amount or parent.consultation_fee_amount <= 0:
            frappe.throw("Consultation fee must be set before recording a settlement.")
        fee_currency = parent.consultation_fee_currency or "EGP"
        if self.currency != fee_currency:
            frappe.throw("Settlement currency must match the consultation fee currency.")
        if self.settlement_reference and frappe.db.exists(
            "EGID Consultation Payment Receipt",
            {"service_request": self.service_request, "settlement_reference": self.settlement_reference},
        ):
            frappe.throw("This consultation settlement reference has already been recorded.")
        existing = frappe.get_all(
            "EGID Consultation Payment Receipt",
            filters={"service_request": self.service_request},
            fields=["amount"],
        )
        total = round(sum((row.amount or 0) for row in existing) + self.amount, 2)
        if total > round(float(parent.consultation_fee_amount), 2):
            frappe.throw("Consultation instalments cannot exceed the agreed fee.")
        self.recorded_by = frappe.session.user
        self.recorded_on = self.recorded_on or frappe.utils.now_datetime()
        self.paid_on = self.paid_on or frappe.utils.now_datetime()
        self.receipt_reference = self.receipt_reference or self.name

    def after_insert(self):
        parent = frappe.get_doc("EGID Service Request", self.service_request)
        rows = frappe.get_all(
            "EGID Consultation Payment Receipt",
            filters={"service_request": self.service_request},
            fields=["amount"],
        )
        total = round(sum((row.amount or 0) for row in rows), 2)
        due = round(float(parent.consultation_fee_amount or 0), 2)
        if total > due:
            frappe.throw("Consultation instalments cannot exceed the agreed fee.")
        parent.consultation_amount_paid = total
        parent.consultation_remaining_balance = round(due - total, 2)
        parent.consultation_payment_status = "Paid" if total == due else "Partially Paid"
        # A new settlement changes the customer-visible financial statement.
        # Invalidate both disclosure approvals until finance and owner re-review it.
        parent.consultation_payment_reviewed_by = None
        parent.consultation_payment_reviewed_on = None
        parent.consultation_payment_review_note = None
        parent.finance_review_status = "Pending Review"
        parent.finance_reviewed_by = None
        parent.finance_reviewed_on = None
        parent.finance_review_note = None
        parent.owner_approval_status = "Awaiting Finance Review"
        parent.owner_approved_by = None
        parent.owner_approved_on = None
        parent.owner_approval_note = None
        previous_payment_action = (
            "egid_consultation_payment_action" in frappe.flags,
            frappe.flags.get("egid_consultation_payment_action"),
        )
        previous_finance_action = (
            "egid_finance_approval_action" in frappe.flags,
            frappe.flags.get("egid_finance_approval_action"),
        )
        frappe.flags.egid_consultation_payment_action = True
        frappe.flags.egid_finance_approval_action = True
        try:
            parent.save(ignore_permissions=True)
        finally:
            if previous_payment_action[0]:
                frappe.flags.egid_consultation_payment_action = previous_payment_action[1]
            else:
                frappe.flags.pop("egid_consultation_payment_action", None)
            if previous_finance_action[0]:
                frappe.flags.egid_finance_approval_action = previous_finance_action[1]
            else:
                frappe.flags.pop("egid_finance_approval_action", None)

    def on_trash(self):
        frappe.throw("Consultation settlement records are append-only and cannot be deleted.")
