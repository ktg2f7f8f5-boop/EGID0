import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class EGIDBrokerageOffer(Document):
    def validate(self):
        from egid_core.security import require_brokerage_operator
        require_brokerage_operator("brokerage_offer_document_workflow")
        case = frappe.get_doc("EGID Brokerage Case", self.brokerage_case)
        mandate = frappe.get_doc("EGID Brokerage Mandate", self.mandate)
        if mandate.brokerage_case != case.name or case.industrial_asset != self.industrial_asset:
            frappe.throw(_("Offer, mandate and case must refer to the same asset and case."))
        if self.is_new() and (self.status != "Submitted" or self.accepted_on):
            frappe.throw(_("New offers must start as Submitted and cannot be pre-accepted."))
        previous = self.get_doc_before_save() if not self.is_new() else None
        if previous and any(map(self.has_value_changed, ("status", "accepted_on"))) and not getattr(frappe.flags, "egid_brokerage_workflow_action", False):
            frappe.throw(_("Offer acceptance and status changes must use the EGID brokerage workflow."))
        if previous and previous.status not in ("Submitted", "Countered") and any(self.has_value_changed(field.fieldname) for field in self.meta.fields if field.fieldname not in ("status", "accepted_on")):
            frappe.throw(_("An accepted offer or a closed one cannot change. Write a new offer."))
        if self.is_new() and getdate(mandate.end_date) < getdate():
            frappe.throw(_("The mandate has ended. A new offer needs a new mandate."))
        if mandate.status != "Active":
            frappe.throw(_("Offers can only be submitted under an active mandate."))
        if self.parent_offer:
            parent = frappe.get_doc("EGID Brokerage Offer", self.parent_offer)
            if parent.brokerage_case != self.brokerage_case or parent.mandate != self.mandate:
                frappe.throw(_("A counter-offer must belong to the same case and mandate."))
        if self.status == "Accepted":
            accepted = frappe.get_all(
                "EGID Brokerage Offer",
                filters={"brokerage_case": self.brokerage_case, "status": "Accepted", "name": ["!=", self.name or ""]},
                pluck="name",
                limit=1,
            )
            if accepted:
                frappe.throw(_("Only one offer can be accepted for a brokerage case."))
        if self.amount is None or self.amount <= 0:
            frappe.throw(_("Offer amount must be greater than zero."))
        if self.parent_offer == self.name:
            frappe.throw(_("An offer cannot be its own counter-offer parent."))
        if self.status == "Accepted" and not self.accepted_on:
            frappe.throw(_("Accepted offers require an acceptance timestamp."))
