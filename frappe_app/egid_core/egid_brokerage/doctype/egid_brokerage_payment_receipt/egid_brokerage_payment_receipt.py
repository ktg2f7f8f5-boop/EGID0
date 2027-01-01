import frappe
from frappe import _
from frappe.model.document import Document


class EGIDBrokeragePaymentReceipt(Document):
    def _deal_stands(self):
        """Money is written down, and approved by the owner, only for a deal whose confirmation still counts. A refusal is always possible."""
        from egid_core.deal_check import require_stands

        deal = (self.is_new() or self.has_value_changed("owner_approval_status") and self.owner_approval_status == "Approved") and frappe.db.get_value("EGID Brokerage Commission", self.commission, "deal")
        if deal:
            require_stands(deal)

    def validate(self):
        if self.is_new():
            from egid_core.security import require_finance_operator
            require_finance_operator("brokerage_receipt_document_create")
        self._deal_stands()
        if not self.receipt_reference:
            self.receipt_reference = self.name
        if self.amount is None or self.amount <= 0:
            frappe.throw(_("Receipt amount must be greater than zero."))
        if self.confirmation_type and self.confirmation_type not in ("Settlement Document", "Settlement Statement", "Manual Confirmation"):
            frappe.throw(_("Choose a supported settlement confirmation type."))
        if self.is_new() and not self.confirmation_type:
            frappe.throw(_("A settlement confirmation type is required."))
        if self.confirmation_type in ("Settlement Document", "Settlement Statement") and not self.evidence_file:
            frappe.throw(_("A private settlement document or statement is required."))
        if self.confirmation_type == "Manual Confirmation" and not (self.confirmation_note or "").strip():
            frappe.throw(_("A reasoned finance confirmation note is required."))
        if self.evidence_file:
            is_private = frappe.db.get_value("File", {"file_url": self.evidence_file}, "is_private")
            if not is_private:
                frappe.throw(_("Commission receipt evidence must be stored as a private file."))
        if self.is_new():
            self.recorded_by = frappe.session.user
            self.reconciliation_status = "Pending Reconciliation"
            self.owner_approval_status = "Pending Owner Approval"
        else:
            previous = self.get_doc_before_save()
            allowed = set()
            if getattr(frappe.flags, "egid_brokerage_receipt_reconciliation", False):
                from egid_core.security import require_finance_operator
                require_finance_operator("brokerage_receipt_reconciliation")
                allowed.update({
                    "reconciliation_status", "reconciled_by", "reconciled_on",
                    "payment_entry", "allocation_reference", "confirmation_note", "notes",
                })
            if getattr(frappe.flags, "egid_brokerage_receipt_owner_approval", False):
                from egid_core.security import require_owner_approver
                require_owner_approver("brokerage_receipt_owner_approval")
                allowed.update({
                    "owner_approval_status", "owner_approved_by",
                    "owner_approved_on", "owner_approval_note",
                })
            if not allowed:
                frappe.throw(_("Settlement receipts are append-only; use the authorized owner or finance workflow."))
            for field in self.meta.fields:
                fieldname = field.fieldname
                if fieldname and fieldname not in allowed and getattr(previous, fieldname, None) != getattr(self, fieldname, None):
                    frappe.throw(_("Settlement receipt details are immutable after recording."))

        # Read the locked commission fields in the same current-read statement.
        # A subsequent frappe.get_doc() could use an older REPEATABLE READ snapshot.
        locked_commission = frappe.db.sql(
            """
            SELECT status, currency, commission_amount
            FROM `tabEGID Brokerage Commission`
            WHERE name = %s
            FOR UPDATE
            """,
            self.commission,
            as_dict=True,
        )
        if not locked_commission:
            frappe.throw(_("The referenced commission does not exist."))
        commission = locked_commission[0]
        if commission.status not in ("Pending", "Invoiced", "Partially Paid"):
            frappe.throw(_("Receipts can only be recorded against an open commission."))
        if self.currency != commission.currency:
            frappe.throw(_("Receipt currency must match the commission currency."))
        # Use locking/current reads for receipt rows as well as the parent commission.
        # Frappe may have performed earlier reads (for example role resolution) in this
        # transaction; under MariaDB REPEATABLE READ, ordinary SELECTs could then reuse
        # an older snapshot even after the parent-row lock was acquired.
        if self.payment_reference:
            duplicate_reference = frappe.db.sql(
                """
                SELECT name
                FROM `tabEGID Brokerage Payment Receipt`
                WHERE commission = %s
                  AND payment_reference = %s
                  AND name != %s
                LIMIT 1
                FOR UPDATE
                """,
                (self.commission, self.payment_reference, self.name),
                as_dict=True,
            )
            if duplicate_reference:
                frappe.throw(_("This commission settlement reference has already been recorded."))

        if self.is_new():
            from egid_core.api.v1.finance import refuse_second_use
            refuse_second_use(self, self.payment_reference, self.evidence_file)

        existing = frappe.db.sql(
            """
            SELECT amount
            FROM `tabEGID Brokerage Payment Receipt`
            WHERE commission = %s
              AND name != %s
              AND reconciliation_status IN ('Pending Reconciliation', 'Reconciled')
              AND owner_approval_status != 'Rejected'
            FOR UPDATE
            """,
            (self.commission, self.name),
            as_dict=True,
        )
        total = sum((row.amount or 0) for row in existing)
        if total + self.amount > commission.commission_amount:
            frappe.throw(_("Receipt evidence would exceed the commission amount."))

    def on_trash(self):
        frappe.throw(_("Payment receipts are append-only and cannot be deleted."))
