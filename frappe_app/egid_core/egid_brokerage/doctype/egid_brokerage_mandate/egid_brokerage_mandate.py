import frappe
from frappe import _
from frappe.model.document import Document


class EGIDBrokerageMandate(Document):
    def validate(self):
        from egid_core.security import (
            require_brokerage_mandate_approver, require_brokerage_operator,
        )
        roles = set(frappe.get_roles(frappe.session.user))
        previous = self.get_doc_before_save() if not self.is_new() else None
        if "EGID Brokerage Officer" in roles:
            require_brokerage_operator("brokerage_mandate_document_workflow")
        elif (
            "System Manager" in roles
            and getattr(frappe.flags, "egid_brokerage_workflow_action", False)
            and previous
            and previous.status != self.status
            and self.status == "Active"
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
        if previous and any(previous.get(field) != self.get(field) for field in ("status", "approved_by", "approved_on")) and not getattr(frappe.flags, "egid_brokerage_workflow_action", False):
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
        terms = ("commission_payer", "commission_tax_treatment", "protection_period_months", "document_template", "contract_text",
                 "disposal_right_checked", "disposal_right_note")
        if previous and previous.status in ("Active", "Completed") and any(previous.get(field) != self.get(field) for field in terms):
            frappe.throw(_("The terms of an approved mandate cannot change. Prepare a new mandate."))
        if self.start_date and self.end_date and self.end_date < self.start_date:
            frappe.throw(_("Mandate end date cannot precede its start date."))
        if self.status == "Active" and not self.approved_by:
            frappe.throw(_("An approved mandate must identify its approver."))
