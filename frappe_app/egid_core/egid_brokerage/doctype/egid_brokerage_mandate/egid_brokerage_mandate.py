import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class EGIDBrokerageMandate(Document):
    def validate(self):
        from egid_core.security import (
            require_brokerage_mandate_approver, require_brokerage_operator,
        )
        from egid_core.deal_check import is_result_of_check
        roles = set(frappe.get_roles(frappe.session.user))
        previous = self.get_doc_before_save() if not self.is_new() else None
        if previous and previous.status == "Active" and self.status == "Completed":
            if not is_result_of_check("mandate", self.name):
                frappe.throw(_("A mandate is completed only by its confirmed deal."), frappe.PermissionError)
        elif "EGID Brokerage Officer" in roles:
            require_brokerage_operator("brokerage_mandate_document_workflow")
        elif (
            "System Manager" in roles
            and getattr(frappe.flags, "egid_brokerage_workflow_action", False)
            and previous
            and previous.status == "Pending Approval"
            and self.status in ("Active", "Draft")
        ):
            require_brokerage_mandate_approver("brokerage_mandate_document_approval")
        else:
            frappe.throw(_("صلاحية إنشاء وتعديل التفويضات للوساطة؛ والاعتماد لمدير نظام مستقل فقط."), frappe.PermissionError)

        case = frappe.get_doc("EGID Brokerage Case", self.brokerage_case)
        if case.industrial_asset != self.industrial_asset or case.client != self.client:
            frappe.throw(_("Mandate asset and client must match its brokerage case."))
        if case.status in ("New", "Lost", "On Hold"):
            frappe.throw(_("Mandates require a qualified and active brokerage case."))
        if self.is_new() and (self.status != "Draft" or self.approved_by or self.approved_on):
            frappe.throw(_("New mandates must start as Draft and cannot be pre-approved."))
        previous = self.get_doc_before_save() if not self.is_new() else None
        if previous and any(map(self.has_value_changed, ("status", "approved_by", "approved_on"))) and not getattr(frappe.flags, "egid_brokerage_workflow_action", False):
            frappe.throw(_("Mandate approval and status changes must use the EGID brokerage workflow."))
        if self.contract_text and self.contract_text != (previous.contract_text if previous else None) and not (
                frappe.flags.egid_brokerage_workflow_action and self.document_template and self.status == "Active"):
            frappe.throw(_("The contract text comes only from an approved template."), frappe.PermissionError)
        if self.commission_basis == "Percentage" and self.commission_value > 100:
            frappe.throw(_("Percentage commission cannot exceed 100%."))
        if self.commission_value is None or self.commission_value <= 0:
            frappe.throw(_("Commission value must be greater than zero."))
        if self.status == "Pending Approval" and not self.commission_payer:
            frappe.throw(_("Write who pays the commission before submitting the mandate."))
        if self.status == "Pending Approval" and not (self.disposal_right_checked and (self.disposal_right_note or "").strip()):
            frappe.throw(_("Check the right to sell or lease this asset, and write what was checked, before submitting the mandate."))
        if (self.protection_period_months or 0) < 0:
            frappe.throw(_("The protection period cannot be negative."))
        # What was sent for approval stays as it was sent. Only the steps themselves and a note may still change.
        steps = {"status", "approved_by", "approved_on", "internal_notes"} | ({"contract_text"} if self.status == "Active" and previous and previous.status == "Pending Approval" else set())
        if previous and previous.status != "Draft" and any(self.has_value_changed(field.fieldname) for field in self.meta.fields if field.fieldname not in steps):
            frappe.throw(_("The terms of a mandate cannot change after it was sent for approval. Take it back first, or prepare a new mandate."))
        if self.start_date and self.end_date and getdate(self.end_date) < getdate(self.start_date):
            frappe.throw(_("Mandate end date cannot precede its start date."))
        if self.status == "Active" and not self.approved_by:
            frappe.throw(_("An approved mandate must identify its approver."))
