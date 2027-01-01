import frappe
from frappe import _
from frappe.model.document import Document


class EGIDBrokerageCommission(Document):
    def before_insert(self):
        from egid_core.security import require_finance_operator
        require_finance_operator("brokerage_commission_document_create")
        if frappe.db.exists("EGID Brokerage Commission", {"deal": self.deal}):
            frappe.throw(_("A brokerage deal can have only one commission record."))
        deal = frappe.get_doc("EGID Brokerage Deal", self.deal)
        mandate = frappe.get_doc("EGID Brokerage Mandate", deal.mandate)
        if deal.status != "Completed" or mandate.status != "Completed":
            frappe.throw(_("Commission snapshots require a completed deal and mandate."))
        from egid_core.deal_check import require_stands
        require_stands(deal)
        self.base_amount = deal.agreed_amount
        self.currency = deal.currency
        self.commission_basis = mandate.commission_basis
        self.commission_value_snapshot = mandate.commission_value
        if mandate.commission_basis == "Percentage":
            expected_amount = round(float(deal.agreed_amount) * float(mandate.commission_value) / 100, 2)
        elif mandate.commission_basis == "Fixed":
            expected_amount = round(float(mandate.commission_value), 2)
        else:
            frappe.throw(_("Mandate commission basis must be Percentage or Fixed."))
        if self.commission_amount and round(float(self.commission_amount), 2) != expected_amount:
            frappe.throw(_("Commission amount must match the approved mandate snapshot."))
        self.commission_amount = expected_amount

    def validate(self):
        from egid_core.security import require_finance_operator, require_owner_approver
        previous = self.get_doc_before_save() if not self.is_new() else None
        settles = bool(previous and getattr(frappe.flags, "egid_brokerage_payment_settlement", False))
        # The owner's decision on a receipt is what settles the commission, so this one change is the owner's.
        (require_owner_approver if settles else require_finance_operator)("brokerage_commission_document_update")
        if previous:
            immutable_snapshot_fields = (
                "deal", "base_amount", "commission_basis",
                "commission_value_snapshot", "commission_amount", "currency",
            )
            if any(
                getattr(previous, field, None) != getattr(self, field, None)
                for field in immutable_snapshot_fields
            ):
                frappe.throw(_("The issued commission and its approved deal/mandate snapshot are immutable."))
        if self.is_new() and (self.status != "Pending" or self.paid_on):
            frappe.throw(_("New commissions must start as Pending and cannot be pre-paid."))
        deal = frappe.get_doc("EGID Brokerage Deal", self.deal)
        if deal.status != "Completed":
            frappe.throw(_("Commission can only be issued for a completed deal."))
        if self.commission_amount is None or self.commission_amount <= 0:
            frappe.throw(_("Commission amount must be greater than zero."))
        if self.commission_basis == "Percentage":
            expected_amount = round(float(self.base_amount) * float(self.commission_value_snapshot) / 100, 2)
        elif self.commission_basis == "Fixed":
            expected_amount = round(float(self.commission_value_snapshot), 2)
        else:
            frappe.throw(_("Commission basis snapshot is missing or invalid."))
        if round(float(self.commission_amount), 2) != expected_amount:
            frappe.throw(_("Commission amount cannot differ from the mandate snapshot."))
        if self.currency != deal.currency or round(float(self.base_amount), 2) != round(float(deal.agreed_amount), 2):
            frappe.throw(_("Commission base amount and currency must match the closed deal."))

        if previous and previous.status != self.status:
            payment_settlement = getattr(frappe.flags, "egid_brokerage_payment_settlement", False)
            # A finance role alone must not permit a manual Desk/API status flip.
            # Only the future ERPNext invoice transaction may set this server flag
            # after creating and linking a verified Draft Sales Invoice.
            invoice_transition = (
                previous.status == "Pending"
                and self.status == "Invoiced"
                and getattr(frappe.flags, "egid_brokerage_invoice_action", False)
            )
            if not payment_settlement and not invoice_transition:
                frappe.throw(_("Commission status changes must use the finance workflow."))

        invoice = ("invoice_reference", "paid_on", *(field.fieldname for field in self.meta.fields if field.fieldname.startswith("erpnext_") or field.fieldname.startswith("invoice_")))
        if not settles and not getattr(frappe.flags, "egid_brokerage_invoice_action", False) and any(
                self.has_value_changed(field) if previous else self.get(field) for field in invoice):
            frappe.throw(_("Payment and invoice details of a commission are written by the finance workflow only."))

        # Only owner/Finance-reconciled external settlement records count toward
        # accounting settlement. Unreviewed evidence never changes the commission status.
        # Use a current locking read: this validation can run immediately after
        # receipt approval, when an earlier ORM read may have established a stale
        # MariaDB REPEATABLE READ snapshot.
        receipts = frappe.db.sql(
            """
            SELECT amount, currency
            FROM `tabEGID Brokerage Payment Receipt`
            WHERE commission = %s
              AND reconciliation_status = 'Reconciled'
              AND owner_approval_status = 'Approved'
            FOR UPDATE
            """,
            self.name,
            as_dict=True,
        )
        total = sum((row.amount or 0) for row in receipts)
        if any(row.currency != self.currency for row in receipts):
            frappe.throw(_("Receipt currency must match the commission currency."))
        if self.status == "Paid" and total != self.commission_amount:
            frappe.throw(_("Commission can only be marked paid when recorded receipts exactly settle it."))
        if total > self.commission_amount:
            frappe.throw(_("Recorded receipts cannot exceed the commission amount."))
        if self.status == "Partially Paid" and not (0 < total < self.commission_amount):
            frappe.throw(_("Partially Paid requires receipts below the full commission amount."))
