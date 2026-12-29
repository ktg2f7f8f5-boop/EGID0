import frappe
from frappe import _
from frappe.model.document import Document


class EGIDBrokerageDeal(Document):
    def before_insert(self):
        from egid_core.security import require_brokerage_operator
        require_brokerage_operator("brokerage_deal_document_create")
        if frappe.db.exists("EGID Brokerage Deal", {"accepted_offer": self.accepted_offer}):
            frappe.throw(_("An accepted brokerage offer can have only one deal record."))

    def validate(self):
        from egid_core.deal_check import is_checking, keep_steps, require_checker
        from egid_core.security import require_brokerage_operator
        before = self.get_doc_before_save() if not self.is_new() else None
        if not is_checking(self, before):
            require_brokerage_operator("brokerage_deal_document_workflow")
            if self.status == "Completed" and before and before.status != "Completed":
                frappe.throw(_("Somebody who did not prepare the deal compares it with the contract and confirms it."), frappe.PermissionError)
        elif self.status == "Completed":
            require_checker(before)
        keep_steps(self, before)
        if self.is_new() and (self.status != "Pending" or self.closed_on):
            frappe.throw(_("New deals must start as Pending and cannot be pre-completed."))
        previous = self.get_doc_before_save() if not self.is_new() else None
        if previous and any(map(self.has_value_changed, ("status", "closed_on"))) and not getattr(frappe.flags, "egid_brokerage_workflow_action", False):
            frappe.throw(_("Deal completion and status changes must use the EGID brokerage workflow."))
        mandate = frappe.get_doc("EGID Brokerage Mandate", self.mandate)
        if mandate.brokerage_case != self.brokerage_case:
            frappe.throw(_("Deal and mandate must refer to the same brokerage case."))
        if mandate.status != "Active":
            frappe.throw(_("A deal can only be opened under an active approved mandate."))
        offer = frappe.get_doc("EGID Brokerage Offer", self.accepted_offer)
        if offer.status != "Accepted":
            frappe.throw(_("A deal must reference an accepted offer."))
        if offer.mandate != self.mandate or offer.industrial_asset != self.industrial_asset or offer.brokerage_case != self.brokerage_case:
            frappe.throw(_("Deal, offer and mandate must refer to the same case, mandate and industrial asset."))
        if mandate.industrial_asset != self.industrial_asset or mandate.client != self.client:
            frappe.throw(_("Deal client and industrial asset must match the approved mandate."))
        if self.agreed_amount != offer.amount or self.currency != offer.currency:
            frappe.throw(_("Agreed deal amount and currency must match the accepted offer."))
        if self.agreed_amount is None or self.agreed_amount <= 0:
            frappe.throw(_("Agreed amount must be greater than zero."))
        if self.status == "Completed" and not self.closed_on:
            frappe.throw(_("Completed deals require a closing timestamp."))
